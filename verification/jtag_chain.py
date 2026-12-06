# SPDX-License-Identifier: Apache-2.0
"""Pin-level chain of independent TAPs for the reset-selected IDCODE/BYPASS demo."""
import argparse
from itertools import product
import json
from pathlib import Path
import random
from tools.host import CheckedHost
from tools.jtag_chain import image,source,scan,parse
from .protocols import TAP
from .top_sim import Top


class Chain:
    def __init__(self, codes, rng, lag=0, stuck=None, bias=7):
        # Physical order beginning at TDI. Each TAP starts in a separate state.
        self.codes=codes;self.states=[rng.choice(list(TAP)) for _ in codes]
        self.widths=[32 if c is not None else 1 for c in codes]
        self.regs=[rng.getrandbits(w) for w in self.widths];self.bias=bias;self.tck=bias&1;self.prior_oe=0;self.clock_releases=[]
        self.tdo=1;self.lag=lag;self.stuck=stuck;self.events=[]
        self.clocks=0;self.had_idle=False;self.end_states=[]

    def inspect(self,t):
        oe=t.state>>8;v=t.state&255
        assert oe in (0,6,7)
        # Resolve weak board bias only on driver-disabled pins. The peer
        # never treats a weak pull-down as an active clamp on a high driver.
        resolved=(oe&v)|(self.bias&~oe)
        ck=resolved&1
        old_states=tuple(self.states)
        if ck and not self.tck:
            self.clocks+=1;incoming=(resolved>>2)&1
            for i,(state,width) in enumerate(zip(self.states,self.widths)):
                old=self.regs[i]
                if state=='shift_dr':self.regs[i]=(old>>1)|(incoming<<(width-1))
                if state=='capture_dr':self.regs[i]=self.codes[i] or 0
                incoming=old&1
                self.states[i]=TAP[state][(resolved>>1)&1]
        if self.tck and not ck and self.states[-1]=='shift_dr':
            self.events.append((t.time+self.lag,self.regs[-1]&1))
        if oe:self.had_idle=True
        if not oe and self.had_idle:
            self.end_states.append(tuple(self.states));self.had_idle=False
        if self.prior_oe&1 and not oe&1:
            self.clock_releases.append((t.time,self.tck,ck,old_states,tuple(self.states)))
        self.tck=ck;self.prior_oe=oe
        while self.events and self.events[0][0]<=t.time:_,self.tdo=self.events.pop(0)
        t.pins(0xf0 | ((self.bias|oe)&7) | ((self.stuck if self.stuck is not None else self.tdo)<<3))


def run(lib):
    rows=[]
    rng=random.Random(0x202712)
    for cfg in ([None], [0x13631093], [None,0x13631093,None], [0x13631093,None,0x06413041],
                [0x13631093]*5, [None]*23, *([rng.getrandbits(30)*2+1 if rng.randrange(2) else None for j in range(4)] for i in range(12))):
        n=sum(1 if c is None else 32 for c in cfg);m=(n+7)//8*8
        for lag in (0,12,21):
            p=Chain(cfg,rng,lag);t=Top(lib,p,6,host_type=CheckedHost)
            try:
                got=scan(t.host,max_bits=m)
                assert got==cfg[::-1] and p.end_states==[tuple(['idle']*len(cfg))]*2
                assert t.state>>8==0 and len(p.clock_releases)==2
                assert all(before==1 and states==after for _,before,_,states,after in p.clock_releases)
                rows.append(dict(near_tdi=cfg,measured_bits=n,budget=m,return_delay_clocks=lag,
                                 result=got,scan_tck_rising=p.clocks,system_clocks=t.time))
            finally:t.close()
    for k,chain,m,stuck in [('low',[0x13631093],64,0),('high',[0x13631093],64,1),
                             ('too long, no marker',[None]*17,16,None),('invalid IDCODE',[0xffffffff],32,None)]:
        p=Chain(chain,rng,5,stuck);t=Top(lib,p,8,host_type=CheckedHost)
        try:
            try:scan(t.host,max_bits=m)
            except ValueError as e:rows.append(dict(control=k,observed=str(e)))
            else:raise AssertionError(k)
        finally:t.close()
    return rows

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--library',required=True,type=Path);p.add_argument('--out',required=True,type=Path)
    a=p.parse_args();r=run(a.library)
    a.out.write_text(json.dumps(r,indent=2)+'\n');print('PASS',len(r),'chain cases')
