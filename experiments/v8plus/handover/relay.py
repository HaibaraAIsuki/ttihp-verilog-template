"""Run one fixed RV32I image with dynamic addresses, one PPE and isolated virtual peers."""
from pathlib import Path
import sys,hashlib,json,random,subprocess as sp,binascii
here=Path(__file__).resolve().parent
lab=here.parents[2]/'runs/v8plus'
base=lab.parents[1]
assert __debug__ and len(sys.argv)==2 and sys.argv[1].isalnum()
out=lab/'handover'/sys.argv[1]
out.mkdir()
def check():
    for file in (lab/'handover/frozen.sha256',base/'SHA256SUMS'):
        sp.run(['sha256sum','--quiet','-c',file],cwd=base,check=True)
check()
sys.path.insert(0,str(base/'experiments/v8plus/protocols'))
import l2
from run import assembler,SDK,sha
from tools.programs import i2c_source
images={}
with (out/'images.hpp').open('w') as f:
    for name,source in [('bus',i2c_source(True,0x52,100)),('ram',(here/'ram.ppe').read_text()),('uart',(base/'programs/uart_tx.ppe').read_text())]:
        words=assembler.assemble(source,encoder=assembler.encode_v6,limit=256)
        crc=binascii.crc_hqx(b''.join(w.to_bytes(2,'big') for w in words),65535)
        images[name]=dict(words=len(words),crc=crc)
        f.write(f'constexpr u16 {name}_code[]={{'+','.join(map(str,words))+'};\n')
        f.write(f'constexpr Image {name}={{{name}_code,{len(words)},{crc}}};\n')
cross='riscv64-unknown-elf-'
sp.run([cross+'g++','-march=rv32i','-mabi=ilp32','-Os','-ffreestanding','-nostdlib','-fno-exceptions','-fno-rtti','-msmall-data-limit=0','-Wall','-Wextra','-Werror','-DHARTS=1','-DLANES=4','-I',SDK,'-I',out,'-T',SDK/'rv.ld',SDK/'crt.S',here/'relay.cpp','-o',out/'relay.elf'],check=True)
sp.run([cross+'objcopy','-O','binary',out/'relay.elf',out/'relay.bin'],check=True)
blob=(out/'relay.bin').read_bytes()
assert len(blob)<=3584
boot=blob.ljust(4096,b'\xa5')
(out/'boot.bin').write_bytes(boot)
wire=b''.join(boot[i:i+4][::-1] for i in range(0,len(boot),4))
wire+=binascii.crc_hqx(wire,65535).to_bytes(2,'big')
commands=[(128 if i<4096 else 144)|x for i,b in enumerate(wire) for x in (b>>4,b&15)]
class Peer:
    faults=0
    def __init__(self,index,reg,answer,delay,stretch):
        self.index,self.reg,self.answer,self.delay=index,reg,answer,delay
        self.first=l2.Bus(165,index,stretch)
        self.last=l2.Bus(reg,answer,stretch)
        self.rx=[];self.bits=[];self.falls=[];self.rises=[]
        self.sck=0;self.ce=0;self.previous=0
        self.active=[];self.clocks=[];self.stopped=0
    def apply(self,t,status,edges):
        n=len(edges)
        oe=t.state>>8
        if not status&4:
            assert not oe,(t.time,status,n,oe)
            if self.previous:self.stopped=t.time
            self.previous=0
            t.pins(255)
            return
        if not self.previous:
            assert not oe and 1<=n<=6
            self.active.append(t.time-self.stopped)
        self.previous=1
        if n in [1,3]:
            (self.first if n==1 else self.last).apply(t,status,edges)
        elif n==2:
            sck=t.state&1;ce=t.state&4
            assert oe in (0,5,7)
            if ce:
                if sck and not self.sck:
                    self.rises.append(t.time)
                    if len(self.rises)<=8:
                        assert oe==7
                        self.bits.append(t.state>>1&1)
                    else:assert oe==5
                if not sck and self.sck:
                    self.falls.append(t.time)
                    if len(self.falls)==8:
                        assert sum(b<<i for i,b in enumerate(self.bits))==0xc1|(self.index<<1)
            if ce and not sck and len(self.falls)>=8:
                assert oe==5 and len(self.falls)<=15
                valid=t.time-self.falls[-1]>=self.delay
                bit=(self.reg>>(len(self.falls)-8))&1
                t.pins(253 if valid and not bit else 255)
            else:t.pins(255)
            self.sck=sck;self.ce=ce
        else:
            assert 4<=n<=6 and oe in (0,1)
            if oe:
                if len(self.rx)==n-4:self.rx.append(bytearray())
                self.rx[-1].append(t.state&1)
            t.pins(255)
    def verify(self):
        obs=self.first.verify()
        assert len(self.active)==(1 if self.index>30 else 6)
        if self.index>30:return dict(first=obs,stopped=True)
        back=self.last.verify()
        assert len(self.rises)==len(self.falls)==15 and len(self.rx)==3
        values=[]
        for samples in self.rx:
            assert len(samples)==4342 and samples[:2]==b'\1\1'
            bits=[samples[i:i+434] for i in range(2,4342,434)]
            assert all(frame==frame[:1]*434 for frame in bits) and bits[0][0]==0 and bits[9][0]==1
            values.append(sum(b[0]<<i for i,b in enumerate(bits[1:9])))
        assert values==[self.index,self.reg,self.answer]
        assert min(self.active[1:])>1
        return dict(first=obs,last=back,uart=values,waits=self.active[1:],delay=self.delay)
rng=random.Random(13020)
l2.records['relay']=dict(boot=sha(out/'boot.bin'),trials=[])
saved=l2.tick
trace=bytearray()
def capture(r,u,p):
    raw=saved(r,u,p)
    trace.extend(bytes([r,u,p])+raw.to_bytes(3,'big'))
    return raw
l2.tick=capture
for index in [31,*range(31),255,0]:
    reg,answer,delay,stretch=(0,255,40,504) if index==0 else (rng.randrange(256),rng.randrange(256),rng.randrange(41),rng.randrange(501))
    trace.clear()
    l2.drive(('relay',commands),Peer(index,reg,answer,delay,stretch),0xe0 if index>30 else 0xc1)
    row=l2.records['relay']['trials'][-1]
    row['sha256']=hashlib.sha256(trace).hexdigest()
    if index in (31,0,30):(out/f'{index}.bin').write_bytes(trace)
    print(index,row['status'],row['clocks'],flush=True)
check()
trials=l2.records['relay']['trials']
assert trials[1]==trials[-1]
res=dict(seed=13020,bytes=len(blob),images=images,frozen=sha(lab/'handover/frozen.sha256'),inputs={f.name:sha(f) for f in (here/'relay.cpp',here/'ram.ppe',Path(__file__),out/'images.hpp')},**l2.records['relay'])
(out/'relay.json').write_text(json.dumps(res,indent=2)+'\n')
