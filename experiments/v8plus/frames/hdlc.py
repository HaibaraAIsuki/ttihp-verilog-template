"""Synchronous full-duplex HDLC bit framing over a fixed-length burst."""
from common import *


def source(n):
    # Strobe every 50 ticks, including the FIFO work between bytes.
    code=['DRIVE 3,0,3',f'COUNT {n}','loop:','TXGET 512']
    for i in range(8):
        # From SCK fall through TXBIT and DELAY to the next rise.
        code+=['TXBIT 1,LSB','DELAY 21' if i==0 else 'DELAY 24',
               'DRIVE 1,1,1','SAMPLE 2,LSB','DELAY 22','DRIVE 1,0,1']
    return '\n'.join(code+['RXPUT 512','LOOP loop','END'])+'\n'


def bits(data):
    return ''.join(f'{v:08b}'[::-1] for v in data)


def frame(data,fail=0):
    reverse=lambda v:int(f'{v:08b}'[::-1],2)
    c=binascii.crc_hqx(bytes(map(reverse,data)),65535)
    fcs=bytes([reverse(c>>8)^255,reverse(c&255)^255^int(fail==3)])
    content=bits(data+fcs).replace('11111','111110')
    if fail==1:content='101010111111111'
    if fail==2:content=content[:-1]
    return '01111110'*2+content+'01111110'


class Peer:
    def __init__(self,tx,rx,why):
        self.tx=tx
        self.rx=rx
        self.why=why
        self.clock=0
        self.out=[]
        self.edges=[]
    def apply(self,t):
        assert t.state>>8 in (0,3)
        clock=t.state&1
        if clock and not self.clock:
            self.out.append(str(t.state>>1&1))
            self.edges.append(t.time)
        self.clock=clock
        level=int(self.rx[len(self.out)]) if len(self.out)<len(self.rx) else 0
        t.pins(251|(level<<2))
    def check(self):
        assert ''.join(self.out)==self.tx
        periods={b-a for a,b in zip(self.edges,self.edges[1:])}
        assert periods=={50},periods
        return dict(bits=len(self.out),period=50,response=self.why)


def cases(rng):
    for i,n in enumerate([2,64,9,16,31,50]):
        tx=b'\xff'*n if i==1 else rng.randbytes(n)
        rx=b'\xff'*n if i==0 else rng.randbytes(n)
        expect=[1,0] if i==0 else [3,0] if i==1 else [0]
        a=frame(tx)
        replies=[frame(rx,x) for x in expect]
        count=(max(map(len,replies+[a]))+7)//8
        hashval=0
        for b in rx:hashval=(hashval*31+b)&0xffffffff
        extra=array('source',tx)+array('checks',expect)+f'static constexpr unsigned width={count},payload={n},reference={hashval}u;\n'
        yield {'link':source(count)},extra,[Peer(a.ljust(8*count,'0'),b.ljust(8*count,'0'),v) for b,v in zip(replies,expect)]


if __name__=='__main__':run('hdlc',0x7e7e,cases)
