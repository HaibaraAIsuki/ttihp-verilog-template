"""Classical CAN arbitration and ACK experiment with a synthetic transceiver."""
from pathlib import Path
import sys,subprocess as sp,random,json
here=Path(__file__).resolve().parent
root=here.parents[2]
sys.path.insert(0,str(here.parent/'protocols'))
import l2
from run import step,sha
l2.LAB=root/'runs/v8plus/can/tx'
l2.LAB.mkdir(exist_ok=True)
sp.run(['sha256sum','-c',l2.OUT/'rtl.sha256'],cwd=root,check=True)
def program(ident,data):
    bits='0'+format(ident,'011b')+'000'+format(len(data),'04b')+''.join(format(x,'08b') for x in data)
    rem=int(bits,2)<<15
    while rem.bit_length()>15:rem^=0xc599<<(rem.bit_length()-16)
    sequence=''
    for b in bits+format(rem,'015b'):
        sequence+=b
        if sequence.endswith(b*5):sequence+=str(1-int(b))
    sequence+='1A'+'1'*11
    lines=['WAIT 1,1,512']+['CALL v'+b for b in sequence]+['DELAY 1','END']
    for key,tx,rx in [('0',0,0),('1',1,1),('A',1,0)]:
        lines += ['v'+key+':',f'DRIVE 1,{tx},1','DELAY 299',f'EXPECT 1,{rx}','DELAY 97','RET']
    return '\n'.join(lines)+'\n'
class Peer:
    def __init__(self,ref,error):
        self.bits=ref
        self.inject=error
        self.faults=int(error is not None)
        self.complete=0;self.first=None;self.aborted=None;self.prev=False
    def apply(self,t,status,edges):
        oe=t.state>>8;v=t.state&1
        assert oe in (0,1)
        if oe and not self.prev:self.first=t.time
        if self.first is not None:
            n,phase=divmod(t.time-self.first,400)
            if oe:
                assert n<len(self.bits)
                bus=self.bits[n]
                assert v==(1 if n==len(self.bits)-12 else bus),(n,phase,v,bus)
                if n==self.inject:bus=1-bus
                t.pins(255 if bus else 253)
            else:
                if self.inject is not None:
                    assert status&8 and n==self.inject and phase==300,(n,phase,status)
                    self.aborted=t.time-self.first
                    self.inject=None
                else:
                    assert n==len(self.bits) and phase==0,(n,phase)
                    self.complete+=1
                self.first=None
                t.pins(255)
        self.prev=bool(oe)
        return False
    def verify(self):
        assert self.complete==1 and (self.aborted is not None)==bool(self.faults)
        return dict(wire_bits=len(self.bits),abort_clock=self.aborted)
rng=random.Random(1300)
for trial in range(13):
    ident=0x555 if trial>=9 else rng.randrange(2048)
    data=[rng.randrange(256) for _ in range(min(trial,8))]
    raw=sp.check_output([l2.LAB.parent/'ref0',str(ident),str(len(data)),*map(str,data)],text=True)
    bits=[int(line[0]) for line in raw.splitlines()]
    fault=None if trial<9 else [1,3,9,len(bits)-12][trial-9]
    if fault is not None and trial!=12:assert bits[fault]==1
    src=program(ident,data)
    steps=([step(src,fault=True)] if fault is not None else [])+[step(src)]
    l2.drive(l2.prepare('tx'+str(trial),steps),Peer(bits,fault))
(here/'tx.json').write_text(json.dumps(dict(seed=1300,sha256=sha(here/'transmit.py'),test=l2.records),indent=2)+'\n')
print(len(l2.records),'tx')
