# SPDX-License-Identifier: Apache-2.0
"""Join actual PPE RTL to an independent I2C target with delayed open-drain rises.

NXP UM10204 section 7.1 gives 30%-to-70% t_r = ln(7/3) * Rp * Cb.
This threshold model uses an ideal low driver and completes a rising transition
at a swept digital input threshold, rounded *up* to a 20 ns sampling tick.
No package, PCB, active pull-up, hysteresis, sink strength or noise is simulated.
"""
import argparse
from dataclasses import dataclass
from math import ceil, log, log1p
from pathlib import Path
import json
import random
from tools.assembler import assemble
from tools.programs import i2c_source, i2c_source_v2
from verification.engine_sim import Engine
from verification.i2c_peer import Bus


@dataclass
class Line:
    up_ticks: int
    high: bool = True
    sinking: bool = False
    crosses: int | None = None

    def level(self, now, sink):
        if sink:
            self.high, self.crosses = False, None
        elif self.sinking:
            self.crosses = now + self.up_ticks
        if self.crosses is not None and self.crosses <= now:
            self.high, self.crosses = True, None
        self.sinking = sink
        return int(self.high)


def rise_ticks(tr_ns, vih):
    if not 0 < vih < 1 or tr_ns < 0:
        raise ValueError('invalid voltage fraction or rise time')
    return ceil(-log1p(-vih)*tr_ns/(20*log(7/3)))


def transaction(d, source, address, reg, reply, read, speed, nack, rise_scl, rise_sda,
                threshold, qualify=0, stop_clamp=0):
    image=assemble(source); d.load(image, od=3); d.cmd(3,(qualify<<4)|3)
    d.pins(0xff); d.step(10); d.start(reg)
    bus=Bus(address,reply,nack)
    scl,sda=Line(rise_ticks(rise_scl,threshold)),Line(rise_ticks(rise_sda,threshold))
    first=d.time
    acked_len=(nack+1) if nack >=0 else (4 if read else 2)
    clamp_until=None
    while True:
        now,s=d.time,d.state
        oe=(s>>8)&255; raw=s&255
        assert not(oe & ~3 or oe & raw), (oe,raw)
        if (stop_clamp and clamp_until is None and len(bus.bytes)==acked_len
                and oe&3 == 3 and bus.width == 0):
            clamp_until=now+stop_clamp
        external_low=clamp_until is not None and now<clamp_until
        # Iterate electrical resolve + target drive changes to a fixed point
        # between engine edges. Only a falling SCL may set target data/ACK.
        for _ in range(4):
            c=scl.level(now,bool(oe&1))
            a=sda.level(now,bool(oe&2) or not bus.target_sda or external_low)
            old_target=bus.target_sda
            bus.observe(now,c,a)
            if old_target==bus.target_sda: break
        else: raise AssertionError('peer failed to settle')
        d.pins(0xfc|(a<<1)|c)
        if s>>24 != 1: break
        assert now-first<70000
        wake=[v for v in (scl.crosses,sda.crosses,clamp_until) if v is not None and v>now]
        d.step(min([512]+[t-now for t in wake]), watch=True)
    expected=[(address<<1,True,True),(reg,True,True)]
    if read: expected.extend([((address<<1)+1,True,True),(reply,False,False)])
    if nack>=0:
        expected=expected[:nack+1];expected[-1]=(expected[-1][0],False,True)
    assert bus.bytes==expected,(bus.bytes,expected,threshold,read,nack)
    assert len(bus.starts)==(2 if read and (nack<0 or nack>=2) else 1)
    if stop_clamp: assert clamp_until is not None, 'injected condition was never reached'
    return {'state':s>>24,'result':(s>>16)&255,'pins_enabled':(s>>8)&255,
            'stop_count':len(bus.stops),'free_until_terminal_ticks':now-bus.stops[0] if bus.stops else None,
            'ticks':now-first, 'timing_ticks':bus.timing(speed) if bus.stops else None}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--library',type=Path,required=True)
    p.add_argument('--rounds',type=int,default=2)
    p.add_argument('--seed',type=int,default=29637)
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args(); d=Engine(a.library); summaries={}
    try:
        for gen in ('initial','wait for SDA'):
            rng=random.Random(a.seed)  # identical peer data and addresses on both revisions
            rows=[];summary={'ordinary':0,'temporary_clamp':0,'stuck_at_stop':0,'missed_bus_free':0,
                              'false_completion':0,'min_bus_free_ticks':{},'min_period_ticks':{}}
            for rate,max_ns in [(100,1000),(400,300)]:
                for read in [False,True]:
                    for nack in [-1,0,1]+([2] if read else []):
                        for vih in [.5,.6,.7]:
                            for tr_c,tr_d in [(0,0),(.25*max_ns,max_ns),(max_ns,.25*max_ns),(max_ns,max_ns)]:
                                for repetition in range(a.rounds):
                                    addr=rng.randrange(8,120);reg=rng.randrange(256); reply=rng.randrange(256)
                                    generator=i2c_source_v2 if gen=='initial' else i2c_source
                                    src=generator(read,addr,rate)
                                    for clamp,label in [(0,'ordinary'),((50_000//rate)*5//4,'temporary_clamp'),
                                                         (65536,'stuck_at_stop')]:
                                        obs=transaction(d,src,addr,reg,reply,read,rate,nack,tr_c,tr_d,vih,
                                                        3 if repetition%2 else 0,clamp)
                                        summary[label]+=1
                                        assert not obs['pins_enabled']
                                        if label=='stuck_at_stop':
                                            assert obs['stop_count']==0
                                            if obs['state']==2: summary['false_completion']+=1
                                            if gen!='initial': assert obs['state']==4
                                            continue
                                        expected_state=2 if nack<0 else 4
                                        assert obs['state']==expected_state, (gen,rate,read,nack,vih,tr_c,tr_d,clamp,obs)
                                        if expected_state==2: assert obs['result']==(reply if read else 0)
                                        free=obs['free_until_terminal_ticks'] or 0
                                        if free<(235 if rate==100 else 65):
                                            summary['missed_bus_free']+=1
                                            assert gen=='initial',(rate,free,obs)
                                        key=str(rate);old=summary['min_bus_free_ticks'].get(key,99999)
                                        summary['min_bus_free_ticks'][key]=min(old,free)
                                        if obs['stop_count']:
                                            pd=obs['timing_ticks'][-1]
                                            summary['min_period_ticks'][key]=min(summary['min_period_ticks'].get(key,99999), pd)
                                        if not rows or len(rows)<20 and (not free or free<min(200,50_000//rate)):
                                            rows.append(dict(rate=rate,read=read,nack=nack,threshold=vih,
                                                             tr_scl_ns=tr_c,tr_sda_ns=tr_d,clamp=clamp,**obs))
            if gen=='initial': assert summary['false_completion'] and summary['missed_bus_free']
            summaries[gen]={**summary,'example_observations':rows}
        a.out.write_text(json.dumps({'seed':a.seed,'rounds':a.rounds,'revisions':summaries},indent=2)+'\n')
        for k,v in summaries.items(): print(k,{i:j for i,j in v.items() if i!='example_observations'})
    finally:d.close()


if __name__=='__main__':main()
