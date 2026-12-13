"""Public TT host-plus-TAP simulation of the 32-bit JTAG identification program."""
import argparse
from pathlib import Path
import random

from tools.jtag_idcode import read_idcode
from verification.protocols import TAP
from verification.top_sim import Top


class IdTarget:
    def __init__(self,code,initial,lag=0,stuck=None):
        self.code=code;self.tap=initial;self.lag=lag;self.stuck=stuck
        self.tck=0;self.shift=0;self.tdo=1
        self.events=[];self.edges=[];self.bits=0;self.updated=0

    def inspect(self,d):
        state=d.state; out=state&255;oe=state>>8&255
        assert oe in (0,7),("unexpected JTAG enables",oe)
        tck=out&oe&1
        if tck!=self.tck:
            self.edges.append((d.time,tck))
            if tck:
                tdi=out>>2&1;tms=out>>1&1
                assert not tdi
                if self.tap=='capture_dr': self.shift=self.code
                if self.tap=='shift_dr':
                    self.shift=self.shift>>1
                    self.bits+=1
                self.tap=TAP[self.tap][tms]
                if self.tap=='reset':
                    self.bits=0;self.updated=0
            else:
                if self.tap=='shift_dr':
                    self.events.append((d.time+self.lag,self.shift&1))
                if self.tap=='update_dr': self.updated+=1
            self.tck=tck
        while self.events and self.events[0][0]<=d.time:
            when,self.tdo=self.events.pop(0)
            assert when==d.time
        d.pins(0xf7 | ((self.tdo if self.stuck is None else self.stuck)<<3))

    def check(self):
        assert self.bits==32 and self.updated==1 and self.tap=='idle'
        assert len(self.edges)==86  # 5 reset + 4 entry + 32 shift + 2 finishing clocks
        assert all(b[0]-a[0]>=25 for a,b in zip(self.edges,self.edges[1:]))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--library',type=Path,default=Path('runs/verification/top/top.so'))
    p.add_argument('--rounds',type=int,default=64)
    p.add_argument('--seed',type=int,default=0x11491)
    args=p.parse_args();rng=random.Random(args.seed)
    for i in range(args.rounds+2):
        code=(rng.getrandbits(31)<<1)|1
        stuck=None if i<args.rounds else i-args.rounds
        target=IdTarget(code,list(TAP)[i%16],i%20,stuck)
        top=Top(args.library,target,half=4+i%25)
        try:
            try: got=read_idcode(top.host,10000)
            except ValueError as exc:
                assert stuck is not None and "IDCODE" in str(exc)
            else: assert stuck is None and got==code,(hex(got),hex(code))
            target.check()
        finally: top.close()
    print(f"PASS seed={args.seed} independent_32_bit_scans={args.rounds} stuck_line_controls=2")


if __name__=='__main__':main()
