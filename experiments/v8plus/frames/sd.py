"""SDHC SPI, bounded R1 and data-token searches with a 512-byte card peer."""
from common import *


def packet(cmd,arg):
    b=bytes([64|cmd])+arg.to_bytes(4,'big')
    r=int.from_bytes(b,'big')<<7
    while r.bit_length()>7:r^=0x89<<(r.bit_length()-8)
    return b+bytes([2*r+1])


def initialize(native=False):
    return f"""DRIVE 11,10,{3 if native else 11}
COUNT 80
pulse:
DELAY 98
DRIVE 1,1,1
DELAY 99
DRIVE 1,0,1
LOOP pulse
END
"""


def source(length):
    assert not length%4
    seq=['DRIVE 11,10,11','DELAY 120','DRIVE 8,0,8',f'COUNT {length//4}','group:']
    seq+=['CALL octet']*4+['LOOP group','DELAY 100','DRIVE 8,8,8','DRIVE 2,2,2','COUNT 8','post:',
                             'DELAY 98','DRIVE 1,1,1','DELAY 99','DRIVE 1,0,1','LOOP post','END','octet:','TXGET 512']
    for _ in range(8):seq+=['TXBIT 1,MSB','DELAY 98','DRIVE 1,1,1','SAMPLE 2,MSB','DELAY 98','DRIVE 1,0,1']
    return '\n'.join(seq+['RXPUT 512','RET'])+'\n'


class Peer:
    def __init__(self,op,arg=0,data=b'',why=0,delay=1):
        self.op=op
        self.arg=arg
        self.data=data
        self.why=why
        self.delay=delay
        self.edges=[]
        self.tx=bytearray()
        self.value=0
        self.prev=0
        self.post=0;self.idle=[]
        self.reply=b''
    def apply(self,t):
        oe=t.state>>8
        assert oe in (0,11) and not oe&4
        clk=t.state&1
        cs=(t.state|~oe)&8
        if clk and not self.prev:
            if cs:
                assert t.state&2
                self.post+=1;self.idle.append(t.time)
            else:
                self.edges.append(t.time)
                self.value=((self.value<<1)|(t.state>>1&1))&255
                if len(self.edges)%8==0:
                    self.tx.append(self.value)
                    if len(self.tx)==6:
                        assert self.tx==packet(self.op,self.arg)
                        self.reply=b'\xff'*(6+self.delay)+self.data
        self.prev=clk
        pos=len(self.edges)
        val=(self.reply[pos//8]>>(7-pos%8))&1 if pos//8<len(self.reply) else 1
        t.pins(251|(val<<2))
    def check(self):
        assert all(y-x==200 for x,y in zip(self.idle,self.idle[1:]))
        if self.op==-1:
            assert self.post==80 and not self.tx
            return dict(idle=self.post)
        assert self.post==8 and len(self.tx)==(536 if self.op==17 else 20)
        assert all(v==255 for v in self.tx[6:])
        periods=[b-a for a,b in zip(self.edges,self.edges[1:])]
        assert min(periods)>=200
        return dict(cmd=self.op,arg=self.arg,r1_delay=self.delay,period=[min(periods),max(periods)],
                    reason=self.why,command=self.tx[:6].hex(),response=self.data[:8].hex(),bytes=len(self.tx))


def cases(rng):
    assert packet(0,0)[-1]==0x95 and packet(8,0x1aa)[-1]==0x87
    for i,lba in enumerate([0,0xffff,rng.randrange(65536),rng.randrange(65536)]):
        data=[bytes(512),bytes([255])*512,rng.randbytes(512),rng.randbytes(512)][i]
        ref=0
        for b in data:ref=(31*ref+b)&0xffffffff
        peers=[Peer(-1),Peer(0,data=b'\x01'),Peer(8,0x1aa,b'\x01\0\0\x01\xaa',delay=7)]
        for busy in [1,0]:peers.extend([Peer(55,data=b'\1'),Peer(41,1<<30,bytes([busy]))])
        peers.append(Peer(58,data=bytes.fromhex('00c0ff8000')))
        checks=[[3,0],[2,0],[2,0],[0]][i]
        for v in checks:
            crc=binascii.crc_hqx(data,0)^int(v==3)
            token=b'\xfe' if v!=2 else (b'\x0b' if i==1 else b'\xff'*32)
            body=b'\0'+b'\xff'*rng.randint(1,5)+token+data+crc.to_bytes(2,'big')
            peers.append(Peer(17,lba,body,v,rng.randint(1,5)))
        extra=f'static constexpr unsigned lba={lba}u,reference={ref}u;\n'+array('checks',checks)
        yield {'idle':initialize(),'small':source(20),'large':source(536)},extra,peers


if __name__=='__main__':run('sd',0x5dc0,cases)
