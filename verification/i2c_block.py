# SPDX-License-Identifier: Apache-2.0
"""Read a register block from a pin-level I2C target through the public TT host port."""
import argparse
import hashlib
import json
from pathlib import Path
import random
from tools.host import CheckedHost, DONE, FAULT, RUNNING, image_crc
from tools.i2c_block import image
from verification.top_sim import Top


class RegisterTarget:
    """A 256-byte store; advance the pointer only when the controller ACKs."""
    def __init__(self, memory, address, nack=None, stretch=None, ticks=0, clamp_stop=False):
        self.memory=memory
        self.addr=address
        self.nack=nack
        self.stretch=stretch
        self.ticks=ticks
        self.clamp_stop=clamp_stop
        self.events=[]
        self.last=3
        self.driving=0
        self.sink_scl=False
        self.sink_sda=False
        self.clamped=False
        self.last_low=False
        self.low_edges=0
        self.active=False
        self.read=False
        self.address_byte=True
        self.pos=self.buf=self.pointer=0
        self.bytes=[];self.starts=[];self.stops=[];self.edges=[]

    def observe(self,now,pins):
        old=self.last;self.last=pins
        scl=pins&1;sda=(pins>>1)&1
        if old&1 and scl and (old^pins)&2:
            if not sda:
                self.starts.append(now)
                self.active=True;self.read=False;self.address_byte=True;self.pos=self.buf=0
            else:
                self.stops.append(now)
                self.active=False
            self.sink_sda=False
        if not self.active or (old&1)==scl:return
        self.edges.append((now,scl))
        if scl:
            self.pos+=1
            if self.pos<=8:self.buf=(self.buf<<1)|sda
            elif self.pos==9:self.bytes.append((self.buf,not bool(sda)))
            else:raise AssertionError("extra data clock")
        else:
            if self.pos==9:
                ack=self.bytes[-1][1]
                if self.address_byte:
                    self.read=ack and bool(self.buf&1) and self.buf>>1==self.addr
                    self.address_byte=False
                elif self.read:
                    if ack:self.pointer=(self.pointer+1)&255
                    else:self.read=False
                elif ack:self.pointer=self.buf
                self.pos=self.buf=0
            if self.pos==8:
                self.sink_sda=not self.read and self.nack!=len(self.bytes) and (
                    not self.address_byte or self.buf>>1==self.addr)
            elif self.read:self.sink_sda=not bool(self.memory[self.pointer] & (128>>self.pos))
            else:self.sink_sda=False

    def inspect(self,t):
        oe=t.state>>8; out=t.state&255
        assert oe&~3==0 and not out&oe,("open-drain violation",oe,out)
        low=bool(oe&1)
        if low and not self.last_low:
            self.low_edges+=1
            if self.low_edges==self.stretch:self.sink_scl=True
        if not low and self.last_low:
            if self.sink_scl and self.ticks is not None:self.events.append((t.time+self.ticks,'release'))
            if self.clamp_stop and self.bytes and not self.bytes[-1][1] and oe&2:self.clamped=True
        self.last_low=low
        while self.events and self.events[0][0]<=t.time:self.events.pop(0);self.sink_scl=False
        for _ in range(3):
            u=255-(int(self.sink_scl) | (int(self.sink_sda or self.clamped)<<1))
            pins=((out|~oe)&u)&3
            if pins==self.last:break
            self.observe(t.time,pins)
        else:raise AssertionError("wire failed to settle")
        t.pins(u)


def run(lib, n, khz, seed, fault='none', late=False, qualify=False, trace=None):
    rng=random.Random(seed)
    memory=bytes(rng.randrange(256) for _ in range(256))
    address=rng.randrange(0x08,0x78)
    start=rng.choice((0xfe,0xff,0,1,rng.randrange(256)))
    nack=int(fault[-1]) if fault.startswith('nack') else None
    tdev=RegisterTarget(memory,address,nack, 34 if fault=='stuck_scl' else 11,
                        None if fault=='stuck_scl' else rng.randrange(10,430), fault=='stuck_stop')
    t=Top(lib,tdev,half=5,trace=trace,host_type=CheckedHost)
    try:
        h=t.host;prog=image(n,address,khz)
        h.load(prog,open_drain=3)
        if qualify:h.select(0,len(prog)-1,3,3)
        h.start(start);begin=t.time;got=bytearray();paused=0
        if late:
            t.advance(120000)
            assert h.status()==RUNNING and (h.page(2)>>2)&3==2
            edges=len(tdev.edges)
            assert t.state>>8&1 and not (tdev.last&1)
            t.advance(80000)
            assert len(tdev.edges)==edges and not (tdev.last&1)
            paused=80000
            if fault=='park':
                h.park()
                assert h.status()==0xa0 and h.page(2)==0x82 and t.state>>8==0
                return dict(n=n,khz=khz,fault=fault,late=late,paused=paused,clocks=t.time-begin,got=0,
                            seed=seed,reg=start,qualify=qualify,words=len(prog),image_crc=image_crc(prog))
        for _ in range(30000):
            t.advance(rng.randrange(300,3800))
            while h.page(2)&1:got.append(h.pop())
            status=h.status()
            if status!=RUNNING:
                while h.page(2)&1:got.append(h.pop())
                break
        else:raise AssertionError('did not terminate')
        expected=bytes(memory[(start+i)&255] for i in range(n))
        header=[(address<<1,True),(start,True),(address<<1|1,True)]
        data=list(zip(expected,[True]*(n-1)+[False]))
        if nack is not None:
            want=header[:nack]+[(header[nack][0],False)]
            assert tdev.bytes==want and len(tdev.stops)==1 and not got and status==FAULT
        elif fault=='stuck_scl':
            assert tdev.bytes==header and not got and not tdev.stops and status==FAULT
        else:
            assert tdev.bytes==header+data,(n,khz,tdev.bytes[:10],header+data[:5])
            assert got==expected and len(tdev.starts)==2
            if fault=='stuck_stop':assert status==FAULT and not tdev.stops
            else:assert status==DONE and len(tdev.stops)==1 and h.page(0)==expected[-1]
        assert t.state>>8==0 and not h.page(2)&1
        period=min((b[0]-a[0] for a,b in zip(tdev.edges,tdev.edges[2:]) if a[1] and b[1]),default=999999)
        assert period>=50000//khz,('clock exceeded requested rate',period)
        return dict(n=n,khz=khz,seed=seed,reg=start,address=address,fault=fault,late=late,paused=paused,
                    qualify=qualify,got=len(got),digest=hashlib.sha256(got).hexdigest(),status=status,
                    starts=len(tdev.starts),stops=len(tdev.stops),words=len(prog),image_crc=image_crc(prog),
                    clocks=t.time-begin,min_period_ticks=period)
    finally:t.close()


def matrix(lib):
    rows=[]
    for khz in (100,400):
        for n in (1,2,3,6,16,32,127,255):
            for qual in (False,True):
                rows.append(run(lib,n,khz,19626+khz+n+qual,late=(n>=3),qualify=qual))
        for f in ('nack0','nack1','nack2','stuck_scl','stuck_stop','park'):
            for q in (False,True):
                rows.append(run(lib,6,khz,86100+khz+q,f,late=f=='park',qualify=q))
    return rows


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--library',required=True,type=Path);p.add_argument('--out',required=True,type=Path)
    a=p.parse_args();rows=matrix(a.library)
    a.out.write_text(json.dumps(rows,indent=2)+'\n')
    print(len(rows),'cases,',sum(x['got'] for x in rows),'received bytes,',sum(x['clocks'] for x in rows),'transaction clocks')
