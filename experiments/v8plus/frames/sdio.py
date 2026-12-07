"""Native 1-bit SDIO. Only CLK, bidirectional CMD and DAT0 are used."""
from common import *
from sd import packet,initialize


def source():
    seq=['DRIVE 3,2,3','COUNT 6','out:','TXGET 512']
    for _ in range(8):seq+=['TXBIT 1,MSB','DELAY 98','DRIVE 1,1,1','DELAY 99','DRIVE 1,0,1']
    seq+=['LOOP out','DRIVE 2,2,0','COUNT 14','in:']
    for _ in range(8):seq+=['DELAY 99','DRIVE 1,1,1','SAMPLE 1,MSB','DELAY 98','DRIVE 1,0,1']
    seq+=['RXPUT 512','LOOP in','WAIT 2,1,512','END']
    return '\n'.join(seq)+'\n'


def response(op,body):
    first=63 if op==5 else op
    pre=bytes([first])+body.to_bytes(4,'big')
    c=int.from_bytes(pre,'big')<<7
    while c.bit_length()>7:c^=0x89<<(c.bit_length()-8)
    return pre+bytes([255 if op==5 else (c<<1)|1])


class Card:
    def __init__(self,op,arg=0,answer=0,delay=8,fault=0):
        self.op=op
        self.arg=arg
        self.answer=answer
        self.delay=delay
        self.fault=fault
        self.clock=0
        self.bits=[]
        self.edges=[]
        self.response=''
        self.busy=0
    def apply(self,t):
        clk=t.state&1
        oe=t.state>>8
        assert oe in (0,1,3)
        if clk and not self.clock:
            self.edges.append(t.time)
            if self.op<0:
                assert oe==3 and t.state&2
            elif len(self.edges)<=48:
                assert oe==3
                self.bits.append(t.state>>1&1)
                if len(self.edges)==48:
                    command=int(''.join(map(str,self.bits)),2).to_bytes(6,'big')
                    assert command==packet(self.op,self.arg)
                    if self.fault!=1:
                        self.response='1'*self.delay+f'{int.from_bytes(response(self.op,self.answer),"big")^(2 if self.fault==3 else 0):048b}'
            else:assert oe==1
        self.clock=clk
        if not clk:
            pos=len(self.edges)-48
            cmd=int(self.response[pos]) if 0<=pos<len(self.response) else 1
            if not cmd:assert not oe&2
            busy=self.op==7 and len(self.response)<=pos<len(self.response)+4 and pos>=48
            if busy:self.busy+=1
            t.pins(249|(cmd<<1)|(int(not busy)<<2))
    def check(self):
        assert len(self.edges)==(80 if self.op<0 else 160)
        periods=[b-a for a,b in zip(self.edges,self.edges[1:])]
        assert min(periods)>=200
        if self.op==7:assert self.busy>0
        return dict(cmd=self.op,arg=self.arg,expected=self.answer,latency=self.delay,error=self.fault,
                    clocks=len(self.edges),period=[min(periods),max(periods)])


def cases(r):
    for i in range(7):
        rca=[1,65535][i] if i<2 else r.randint(1,65535)
        addr=[0,8,9,10,11,0x12,0x13][i]
        val=r.randrange(256) if i else 0x32
        checks=[[1,0],[3,0]][i] if i<2 else [0]
        p=[Card(-1),Card(5,0,0x10ff8000),Card(5,0xff8000,0x90ff8000),
           Card(3,0,(rca<<16)|0x500),Card(7,rca<<16,0x700)]
        for fault in checks:
            delay=[2,63][i] if i<2 else r.randint(3,62)
            p.append(Card(52,addr<<9,0x1000|val,delay,fault))
        extra=f'static constexpr unsigned address={addr},expected={val};\n'+array('checks',checks)
        yield {'idle':initialize(True),'native':source()},extra,p


if __name__=='__main__':run('sdio',0x5d10,cases)
