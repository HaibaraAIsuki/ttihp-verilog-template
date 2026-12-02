# SPDX-License-Identifier: Apache-2.0
"""Independent serial peer for the persistent V6 echo. No host polling during a session."""
import argparse
import hashlib
import json
from pathlib import Path
import random
from tools.host import CheckedHost, DONE, image_crc
from tools.uart_service import image
from verification.top_sim import Top


class Peer:
    def __init__(self):
        self.events=[]
        self.rx=self.tx=1
        self.transitions=[]

    def inspect(self, top):
        oe, data = top.state >> 8, top.state & 255
        assert oe in (0,1)
        tx = (data & 1) if oe else 1
        if tx != self.tx:
            self.transitions.append((top.time,tx))
            self.tx=tx
        while self.events and self.events[0][0] == top.time:
            _,self.rx=self.events.pop(0)
        if self.events: assert self.events[0][0]>top.time
        top.pins(253 | self.rx<<1)

    def send(self, top, byte, width, rng, kind):
        start=top.time+rng.randint(20,16*width)
        if kind=="glitch":
            self.events=[(start,0),(start+rng.randint(1,width//3),1)]
        elif kind=="break":
            self.events=[(start,0),(start+rng.randint(13,27)*width,1)]
        else:
            t=start
            for bit in [0]+[(byte>>i)&1 for i in range(8)]+[int(kind=="good"),1]:
                self.events.append((t,bit))
                t+=rng.randint(round(width*.984),round(width*1.016))
        # Leave one-bit idle after a bad stop. A valid transaction may already
        # be replying during the later half of the request stop interval.
        end=self.events[-1][0]+12*width
        self.transitions.clear()
        top.advance(end-top.time)
        tr=self.transitions[:]
        if kind!="good":
            assert not tr,(kind,byte,tr)
            return None
        assert tr and tr[0][1]==0
        echo=tr[0][0]
        assert 9*width<echo-start<10*width
        # Derive a byte from the eight bit centers, independently of transition count.
        def level(t):
            return next((v for edge,v in reversed(tr) if edge<=t),1)
        samples=[level(echo+i*width+width//2) for i in range(10)]
        value=sum(samples[1+i]<<i for i in range(8))
        assert (samples[0],value,samples[9])==(0,byte,1),(tr,samples,byte)
        assert all((at-echo)%width==0 for at,_ in tr)
        assert all(echo<=at<=echo+9*width for at,_ in tr)
        return echo-start


class CountingHost(CheckedHost):
    def _send(self, *args, **kwargs):
        self.commands=getattr(self,'commands',0)+1
        return super()._send(*args, **kwargs)


def run(library,baud,seed,rounds,trace=None):
    rng=random.Random(seed);peer=Peer()
    t=Top(library,peer,trace=trace,host_type=CountingHost)
    h=t.host; widths={9600:5208,115200:434}
    try:
        words=image(baud); h.load(words);h.start(0xba)
        baseline=getattr(h,'commands',0)
        assert baseline > 0, "host command counter was not connected"
        period=widths[baud]
        cases=[('good',byte) for byte in range(256)]*rounds
        for k in ('glitch','break','bad_stop'):
            cases += [(k,rng.randrange(256)) for _ in range(32*rounds)]
        rng.shuffle(cases)
        ticks=[]
        for kind,byte in cases:
            delta=peer.send(t,byte,period,rng,kind)
            if delta:ticks.append(delta)
        assert h.commands==baseline
        final=t.time
        h.request_stop()
        assert h.status()==DONE and t.state>>8==0
        return dict(baud=baud,seed=seed,words=len(words),crc=f'{image_crc(words):04X}',
            transactions=len(cases),valid_replies=len(ticks),no_reply=len(cases)-len(ticks),
            first_start_to_reply_ticks=[min(ticks),max(ticks)],engine_clocks=final,
            host_commands_during_series=0)
    finally:t.close()


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--library',required=True,type=Path);p.add_argument('--out',type=Path)
    p.add_argument('--rounds',type=int,default=1);p.add_argument('--seed',type=int,default=41209)
    p.add_argument('--baud',type=int,nargs='+',default=[9600,115200])
    a=p.parse_args()
    result=[run(a.library,b,a.seed+i,a.rounds) for i,b in enumerate(a.baud)]
    report={'results':result,'library_sha256':hashlib.sha256(a.library.read_bytes()).hexdigest()}
    if a.out:a.out.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report))
