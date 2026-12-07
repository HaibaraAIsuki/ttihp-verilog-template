"""A pre-existing I2C image, a new three-wire program and the identical I2C image."""
import sys,hashlib,subprocess as sp,binascii,json,random
from pathlib import Path
here=Path(__file__).resolve().parent
root=here.parents[2]
lab=root/'runs/v8plus'
base=lab.parents[1]
assert __debug__ and len(sys.argv)==2 and sys.argv[1].isalnum()
out=lab/'handover'/sys.argv[1]
out.mkdir(exist_ok=False)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def check():
    sp.run(['sha256sum','--quiet','-c',lab/'handover/frozen.sha256'],cwd=base,check=True)
    sp.run(['sha256sum','--quiet','-c','SHA256SUMS'],cwd=base,check=True)
check()
sys.path.insert(0,str(base/'experiments/v8plus/protocols'))
import l2
l2.LAB=out
original=l2.tick
samples=[]
def record(r,u,p):
    v=original(r,u,p)
    samples.append((r,u,p,v))
    return v
l2.tick=record

class ThreeWire:
    faults=0
    def __init__(self,addr,value,delay):
        self.addr,self.value,self.delay=addr,value,delay
        self.cmd=[]; self.rises=[]; self.falls=[]; self.launched=[]
        self.ce=self.clk=0
        self.reply=None
        self.data=None
        self.end=self.release=None
    def apply(self,t,status,edges):
        n=t.time
        oe=t.state>>8
        clk,data,ce=[t.state>>b&1 for b in range(3)]
        assert oe in (0,5,7) and not (oe&2 and self.reply is not None),(n,oe,self.reply)
        if ce and not self.ce:
            assert not clk and self.end is None
            self.begin=n
        if ce:
            assert oe&5==5
            level=data if oe&2 else None
            if level!=self.data:
                if self.rises:assert n-self.rises[-1]>=14
                self.changed=n
                if level is None:self.release=n
                self.data=level
            if clk and not self.clk:
                if self.falls:assert n-self.falls[-1]>=50
                else:assert n-self.begin>=200
                self.rises.append(n)
                if len(self.rises)<=8:
                    assert oe==7 and n-self.changed>=10
                    self.cmd.append(data)
                else:assert oe==5
                self.reply=None
            if not clk and self.clk:
                assert n-self.rises[-1]>=50
                self.falls.append(n)
                if len(self.falls)>=8:
                    assert oe==5 and self.release<n
                    if len(self.falls)==8:assert self.cmd==[(0xc1|self.addr<<1)>>i&1 for i in range(8)]
                    self.due=n+self.delay
            if len(self.falls)>=8 and not clk and n==self.due:
                self.reply=self.value>>(len(self.falls)-8)&1
                self.launched.append(n)
        elif self.ce:
            assert not clk and n-self.falls[-1]>=12
            self.end=n
            self.reply=None
        if self.reply is not None:assert not oe&2
        t.pins(253 if self.reply==0 else 255)
        self.clk,self.ce=clk,ce
    def verify(self):
        assert len(self.rises)==len(self.falls)==15 and len(self.launched)==8 and self.end
        return dict(address=self.addr,reply=self.value,delay=self.delay,cmd=self.cmd,
            release_before_reply=self.falls[7]-self.release,hold=self.release-self.rises[7],
            min_half=min(b-a for a,b in zip(sorted(self.rises+self.falls),sorted(self.rises+self.falls)[1:])),ce_setup=self.rises[0]-self.begin)

def controls(blob):
    wire=b''.join(blob[i:i+4][::-1] for i in range(0,len(blob),4))
    wire+=binascii.crc_hqx(wire,65535).to_bytes(2,'big')
    return [(128 if i<4096 else 144)|x for i,b in enumerate(wire) for x in (b>>4,b&15)]
def packed(seq):return b''.join(bytes([r,u,p])+v.to_bytes(3,'big') for r,u,p,v in seq)
a=base/'runs/v8plus/protocols/l2/i2c_2/boot.bin'
assert sha(a)==json.loads((a.parents[1]/'result.json').read_text())['records']['i2c_2']['boot']
l2.records['prior']=dict(boot=sha(a),trials=[])
def prior():
    samples.clear()
    l2.drive(('prior',controls(a.read_bytes())),l2.Bus(165,90,504))
    return samples.copy()
first=prior()
source=(here/'ram.ppe').read_text()
def build(addr,value):
    return l2.prepare(f'ram{addr}',[l2.step(source,arg=0xc1|(addr<<1),result=value)])
def drive(b,addr,value,delay,wrong=False):
    samples.clear()
    l2.drive(b,ThreeWire(addr,value,delay),0xe0 if wrong else 0xc1)
    return samples.copy()
b=build(0,0x96)
good=drive(b,0,0x96,40)
bad=drive(b,0,0x97,0,True)
assert prior()==first
print('Primary A-B-bad-A',len(first),len(good),len(bad),flush=True)
for name,seq in [('i2c',first),('three',good),('wrong',bad)]:
    (out/(name+'.bin')).write_bytes(packed(seq))
rng=random.Random(1302)
for addr in range(31):
    value=0x96 if addr==0 else {1:0,2:255,3:0x55,4:0xaa}.get(addr,rng.randrange(256))
    program=b if not addr else build(addr,value)
    for delay in (0,40,rng.randrange(1,40)):
        drive(program,addr,value,delay)
    drive(program,addr,value^(1<<(addr%8)),40,True)
assert prior()==first
check()
rec=dict(seed=1302,source=sha(here/'ram.ppe'),script=sha(Path(__file__)),frozen=sha(lab/'handover/frozen.sha256'),
         captures={f.stem:sha(f) for f in out.glob('*.bin')},records=l2.records)
(out/'results.json').write_text(json.dumps(rec,indent=2)+'\n')
print('PASS',sum(len(v['trials']) for v in l2.records.values()),'trials')
