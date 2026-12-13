"""Management clients on the C+ public pins with separately generated wire stimuli."""
from pathlib import Path
import sys, json, os
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
sys.path.insert(0,str(HERE.parent/'protocols'))
from run import (OUT,SDK,Pins,compact,assembler,sha,sp,random,binascii,Device,
                 mdio_decode,peripheral,RegisterTarget)
from l2 import tick
from tools.i2c_block import source as block
from tools.programs import i2c_source
from experiments.v7_management.reference import remainder
LAB=ROOT/'runs/v8plus/management'
SEED=0xDC700
RX=(HERE/'target.ppe').read_text()


def hash32(data):
    x=0
    for b in data:x=(31*x+b)&0xffffffff
    return x


def program(d,jobs):
    unique={}
    header=''
    records=[]
    for src,op,arg,value,v,peer in jobs:
        if src not in unique:
            words=assembler.assemble(src,encoder=assembler.encode_v6,limit=256)
            crc=binascii.crc_hqx(b''.join(i.to_bytes(2,'big') for i in words),65535)
            num=len(unique)
            (d/f'image{num}.ppe').write_text(src)
            header+=f'static constexpr u16 w{num}[]={{'+','.join(map(str,words))+'};\n'
            unique[src]='{w%d,%d,%d}'%(num,len(words),crc)
        records.append('{%s,%s,%du,%du,%s}'%(unique[src],op,arg,value,v))
    (d/'jobs.hpp').write_text(header+'static constexpr Job jobs[]={'+','.join(records)+'};\n')
    sp.run(['riscv64-unknown-elf-g++','-march=rv32i','-mabi=ilp32','-Os','-ffreestanding','-nostdlib',
            '-fno-exceptions','-fno-rtti','-fno-threadsafe-statics','-msmall-data-limit=0','-fno-use-cxa-atexit',
            '-Wall','-Wextra','-Werror','-fstack-usage','-DHARTS=1','-DLANES=4','-I',SDK,'-I',d,'-T',SDK/'rv.ld',
            SDK/'crt.S',HERE/'client.cpp','-o',d/'fw.elf'],check=True,cwd=d)
    sp.run(['riscv64-unknown-elf-objcopy','-O','binary',d/'fw.elf',d/'fw.bin'],check=True)
    data=(d/'fw.bin').read_bytes()
    assert len(data)<=3584
    boot=data.ljust(4096,b'\xa5')
    (d/'boot.bin').write_bytes(boot)
    wire=b''.join(boot[i:i+4][::-1] for i in range(0,4096,4))
    return wire+binascii.crc_hqx(wire,65535).to_bytes(2,'big')


class Mdio:
    def __init__(self,rd,phy,reg,value,failure):
        self.params=(phy,reg,rd,value,failure)
        self.peer=Device('read' if rd else 'write',phy,reg,value,failure)
    def apply(self,t):self.peer.inspect(t)
    def check(self):
        p=self.peer
        val=mdio_decode(p.rows,*self.params)
        rises=[t for (_,old,_,_),(t,new,oe,_) in zip(p.rows,p.rows[1:]) if (new&oe&1) and not old&1]
        intervals=[b-a for a,b in zip(rises,rises[1:])]
        assert min(intervals,default=50)>=50
        return dict(params=self.params,decode=val,rises=len(rises),period=[min(intervals,default=None),max(intervals,default=None)])


class Target:
    def __init__(self,raw,read,stuck=False):
        self.raw=raw
        self.read=read
        m=bytearray(256)
        if read:
            for j,v in enumerate(raw[3:]):m[(raw[1]+j)&255]=v
        self.p=RegisterTarget(m,raw[0]>>1,stretch=11 if stuck else 0,ticks=None if stuck else 0)
        self.stuck=stuck
    def apply(self,t):self.p.inspect(t)
    def check(self):
        p=self.p
        if self.stuck:assert p.sink_scl and not p.stops and len(p.bytes)==1
        else:
            assert p.bytes==[(b,not self.read or k+1<len(self.raw)) for k,b in enumerate(self.raw)],(p.bytes,self.raw)
            assert len(p.stops)==1 and len(p.starts)==1+int(self.read)
        rises=[n for n,v in p.edges if v]
        gap=min(b-a for a,b in zip(rises,rises[1:]))
        assert gap>=500
        return dict(wire=bytes(b for b,_ in p.bytes).hex(),min_period=gap,starts=len(p.starts),stops=len(p.stops))


class Sender:
    """Independent open-drain external SMBus controller. Time and sample every ACK."""
    def __init__(self,packet):
        self.data=packet
        self.acks=0
        self.begin=None
        self.stop=False
    def apply(self,t):
        if self.begin is None:self.begin=t.time
        n=t.time-self.begin
        assert t.state in (0,512),('open drain',t.state)
        if n<50:v=3
        elif n<300:v=1
        elif n<300+4500*len(self.data):
            byte,rem=divmod(n-300,4500)
            bit,part=divmod(rem,500)
            sda=1 if bit==8 else self.data[byte]>>(7-bit)&1
            v=(sda<<1)|int(part>=250)
            if part==369:
                assert bool(t.state&512)==(bit==8),(byte,bit,t.time,t.state)
                if bit==8:self.acks+=1
        else:
            offset=n-300-4500*len(self.data)
            if offset<250:v=0
            elif offset<500:v=1
            else:v=3;self.stop=True
        t.pins(v|252)
    def check(self):
        assert self.acks==len(self.data) and self.stop,(self.acks,len(self.data),self.stop)
        return dict(wire=self.data.hex(),acks=self.acks,period=500)


def execute(name,jobs):
    d=LAB/name
    d.mkdir(exist_ok=True)
    cmds=program(d,jobs)
    for rst in (0,0,1,1,1,1):assert not tick(rst,0,255)&0xff00
    for i,b in enumerate(cmds):
        for nib in (b>>4,b&15):
            raw=tick(1,(128 if i<4096 else 144)|nib,255)
            assert not raw&0xa0ff00
    assert raw>>16==0x51 and tick(1,64,255)>>16==0xc0
    t=Pins()
    records=[]
    prev=0
    idx=-1
    for n in range(1,2_500_001):
        raw=tick(1,0,t.signal)
        status=raw>>16
        assert not raw&0xaa00 and status&0xd0==0xc0,(name,n,hex(raw))
        t.state=compact(raw)|(compact(raw>>8)<<8)
        t.time=n
        if status&4 and not prev&4:
            idx+=1
            src,op,arg,expected,v,peer=jobs[idx]
            start=n
        if (status|prev)&4:peer.apply(t)
        if not status&4:
            assert not t.state
            t.pins(255)
            if prev&4:
                assert bool(status&8)==(v=='WIRE'),(name,n,idx,hex(status),v)
                records.append(dict(op=op,arg=arg,expected=expected,verdict=v,start=start,clocks=n-start,
                                    image=unique_hash(src),peer=peer.check()))
        if status&0x21:break
        prev=status
    assert status==0xc1 and idx==len(jobs)-1 and len(records)==len(jobs),(name,n,idx,hex(status))
    out=dict(clocks=n,boot=sha(d/'boot.bin'),jobs=sha(d/'jobs.hpp'),size=(d/'fw.bin').stat().st_size,transactions=records)
    (d/'result.json').write_text(json.dumps(out,indent=2)+'\n')
    print(name,n,[r['verdict'] for r in records],flush=True)
    return out


def unique_hash(src):
    import hashlib
    return hashlib.sha256(src.encode()).hexdigest()


def mdio(r):
    for i in range(10):
        phy,reg,val=[(0,0,0),(31,31,65535)][i] if i<2 else (r.randrange(32),r.randrange(32),r.randrange(65536))
        def job(rd,fail=None):
            return (peripheral.mdio_source(phy,reg,rd),'MDIO_R' if rd else 'MDIO_W',val>>8,val,
                    'WIRE' if fail else 'OK',Mdio(rd,phy,reg,val,fail))
        yield str(i),([job(True,'absent')] if i==0 else [])+[job(False),job(True)]


def read(op,cmd,data,value,verdict='OK'):
    frame=bytes([128,cmd,129])+data
    frame+=bytes([remainder(frame)^(verdict=='PEC')])
    return (block(len(data)+1,0x40,100),op,cmd,value,verdict,Target(frame,True,verdict=='WIRE'))


def write(raw):
    src=i2c_source(False,raw[0]>>1,100)
    words=''.join(f'TXIMM {n}\nCALL write_byte\n' for n in raw[1:])
    src=src.replace('TXRELOAD\nCALL write_byte\n',words)
    return (src,'WRITE',0,0,'OK',Target(raw,False))


def smbus(r):
    for i,n in enumerate([1,32]+[r.randint(2,31) for _ in range(5)]):
        v=r.randrange(65536) if i>1 else (0 if i==0 else 65535)
        data=r.randbytes(n)
        def word(vd):return read('WORD',0x31,v.to_bytes(2,'little'),v,vd)
        def chunk(count,vd):return read('BLOCK',0x53,bytes([count])+data,hash32(data),vd)
        first=[word('WIRE'),word('PEC'),chunk(0,'COUNT'),chunk(33,'COUNT'),chunk(n-1,'COUNT'),chunk(n,'PEC')]
        yield str(i),([first[i]] if i<len(first) else [])+[word('OK'),chunk(n,'OK')]


def pmbus(r):
    for i in range(6):
        page=[0,1,2,3,4,5][i]
        raw=bytes([128,0,page])
        val=[0,65535,608][i] if i<3 else r.randrange(65536)
        exp=[16,31,23][i] if i<3 else r.randint(16,31)
        mode=read('MODE',32,bytes([exp]),exp)
        status=read('STATUS',0x79,bytes(2),0)
        value=read('VOUT',0x8b,val.to_bytes(2,'little'),val<<(exp-16))
        first=[read('MODE',32,b'\x40',0,'FORMAT'),read('STATUS',0x79,b'\x00\x80',0,'DEVICE'),
               read('MODE',32,b'\x17',23,'PEC')]
        yield str(i),[write(raw+bytes([remainder(raw)]))]+([first[i]] if i<3 else [])+[mode,value,status]


def run(which,index):
    assert __debug__
    sp.run(['sha256sum','-c',OUT/'rtl.sha256'],cwd=ROOT,check=True)
    assert sha(OUT/'cplus.so')==json.loads((OUT/'results.json').read_text())['inputs'][str((OUT/'cplus.so').relative_to(ROOT))]
    r=random.Random(SEED+index)
    ledger={}
    for name,jobs in which(r):
        ledger[name]=execute(which.__name__+'_'+name,jobs)
    (LAB/(which.__name__+'.json')).write_text(json.dumps(dict(seed=SEED+index,cases=ledger),indent=2)+'\n')


def frame(flags,payload,reply=True,bad=False):
    base=bytes([64,15,len(payload)+5,97,1,8,9,flags]) if reply else bytes([96,15,len(payload)+5,65,1,9,8,flags])
    return base+payload+bytes([remainder(base+payload)^int(bad)])


def mctp(r):
    for tag in range(8):
        seq=tag%4
        data=bytes([0x7e,0x12,0x34])+r.randbytes(61)
        tail=r.randbytes([1,64,2,63,16,32,9,43][tag])
        def fragment(flags,payload,verdict='OK'):
            return (RX,'FRAG',64+len(tail),hash32(data+tail),verdict,Sender(frame(flags,payload,bad=verdict=='PEC')))
        first=128|seq<<4|8|tag
        last=64|((seq+1)%4)<<4|8|tag
        jobs=[]
        if tag<5:
            jobs.append(fragment(first,data))
            wrong=[(last^1,'TAG'),(last^16,'SEQUENCE'),(last^64,'SEQUENCE'),(last|128,'SEQUENCE'),(last,'PEC')][tag]
            jobs.append(fragment(wrong[0],tail,wrong[1]))
        if tag==5:jobs.append(fragment(last,tail,'SEQUENCE'))
        yield str(tag),jobs+[fragment(first,data),fragment(last,tail)]


def pldm(r):
    for i in range(8):
        tid=[0,254,1][i] if i<3 else r.randint(1,254)
        iid=[0,31][i] if i<2 else r.randrange(32)
        tag=i
        def command():
            return write(frame(0xc8|tag,bytes([1,128|iid,0,2]),reply=False))
        def reply(v='OK'):
            payload=bytes([1,iid^int(v=='STALE'),0,2,1 if v=='COMPLETION' else 0])
            if v!='COMPLETION':payload+=bytes([255 if v=='DATA' else tid])
            packet=frame(0xc0|(tag^int(v=='TAG')),payload,bad=v=='PEC')
            return (RX,'TID',iid|(tag<<5),tid,v,Sender(packet))
        jobs=[command()]
        if i<5:
            v=['STALE','COMPLETION','TAG','PEC','DATA'][i]
            jobs.append(reply(v))
            if v not in ('STALE','TAG'):jobs.append(command())
        yield str(i),jobs+[reply()]


if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    LAB.mkdir(exist_ok=True)
    for index,fn in enumerate((mdio,smbus,pmbus,mctp,pldm),1):
        if len(sys.argv)==1 or fn.__name__ in sys.argv[1:]:run(fn,index)
