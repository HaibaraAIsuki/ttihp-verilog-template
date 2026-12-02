# SPDX-License-Identifier: Apache-2.0
"""Check autonomous response programs with timed inputs; send no host command after START."""
import argparse
from bisect import bisect_right
from collections import Counter
import json
from pathlib import Path
import random
from experiments.forward.firmware import assemble_forward,echo_source,sensor_source
from tools.programs import bit_period
from verification.engine_sim import Engine
from verification.i2c_peer import Bus


def line(state,lane):
    return ((state>>lane)&1) if state&(1<<(8+lane)) else 1  # external idle high


class UartCapture:
    def __init__(self,lane):self.lane=lane;self.old=1;self.transitions=[]
    def see(self,t,state):
        bit=line(state,self.lane)
        if bit!=self.old:self.transitions.append((t,bit));self.old=bit
        if bit==0:assert state&(1<<(8+self.lane)), 'phantom driven-low UART'
    def check(self,byte,period,terminal):
        start=self.transitions[0][0]
        wanted=[0]+[(byte>>k)&1 for k in range(8)]+[1]
        prev=1; expected=[]
        for i,bit in enumerate(wanted):
            if bit!=prev:expected.append((start+i*period,bit))
            prev=bit
        assert self.transitions==expected,(byte,self.transitions,expected)
        assert terminal>=start+10*period,(start,period,terminal)
        return start


def uart_case(d,image,byte,baud,rng,stop=1,absent=False,old=False,phase=0):
    period=bit_period(baud); d.load(image);d.pins(255);d.step(6);d.start(byte^0x5a)
    start=d.time+8+phase
    ext=[];t=start
    if not absent:
        for b in [0]+[(byte>>k)&1 for k in range(8)]+[stop,1]:
            ext.append((t,b));t+=rng.randint(round(period*.982),round(period*1.018))
    cap=UartCapture(0); b=1; now=d.time; first=now
    while True:
        assert now-first<130000
        cap.see(now,d.state)
        if d.state>>24!=1:break
        if ext and ext[0][0]==now:_,b=ext.pop(0)
        d.pins(253|(b<<1))
        d.step(min([600]+[e-now for e,_ in ext if e>now]),watch=True);now=d.time
    assert not(d.state&0xff00)
    if old or absent or not stop:
        assert d.state>>24==4 and not cap.transitions,(byte,d.state,cap.transitions)
        return None
    assert d.state>>24==2 and (d.state>>16)&255==byte
    return cap.check(byte,period,now)-start


def sensor_case(d,image,reg,reply,rate,baud,nack=-1,stretch=0,clamp=False,old=False):
    d.load(image,3);d.pins(255);d.step(6);d.start(reg)
    now,start=d.time,d.time;cap=UartCapture(2); bus=Bus(0x52,reply,nack)
    prev_low=False; pulses=0; stretch_until=None; stretching=False;clamped=False
    while True:
        s=d.state;cap.see(now,s);oe=(s>>8)&255;out=s&255
        assert not(oe & out & 3 or oe & ~7)
        low=bool(oe&1)
        if low and not prev_low:
            pulses+=1
            if pulses==6 and stretch:stretching=True
        if prev_low and not low:
            if stretching:stretch_until=now+stretch
            if clamp and len(bus.bytes)==4 and oe&2: clamped=True
        if stretch_until is not None and now>=stretch_until:stretching=False;stretch_until=None
        prev_low=low
        def pins():return 252|int(not stretching)|(int(not clamped and bus.target_sda)<<1)
        resolved=(out|~oe)&pins()
        bus.observe(now,resolved&1,(resolved>>1)&1)
        after=(out|~oe)&pins()
        if (after^resolved)&3:bus.observe(now,after&1,(after>>1)&1)
        d.pins(pins())
        if s>>24!=1:break
        assert now-start<150000
        d.step(min([2048]+([stretch_until-now] if stretch_until is not None else [])),watch=True);now=d.time
    assert not(d.state&0xff00)
    expected=[(0xa4,True,True),(reg,True,True),(0xa5,True,True),(reply,False,False)]
    if nack>=0:expected=expected[:nack]+[(expected[nack][0],False,True)]
    assert bus.bytes==expected,(bus.bytes,expected)
    if old or nack>=0 or clamp:
        assert d.state>>24==4 and not cap.transitions
        assert len(bus.stops)==(0 if clamp else 1)
        return None
    assert d.state>>24==2 and (d.state>>16)&255==reply
    assert len(bus.stops)==1;bus.timing(rate)
    uart_t=cap.check(reply,bit_period(baud),now)
    assert uart_t>=bus.stops[0]+(235 if rate==100 else 65)
    return uart_t-bus.stops[0]


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--rtl',type=Path,required=True)
    p.add_argument('--old',action='store_true',help='old V5 must fault on A101 without a response')
    p.add_argument('--out',type=Path,required=True);p.add_argument('--rounds',type=int,default=32)
    p.add_argument('--seed',type=int,default=20270118);a=p.parse_args()
    rng=random.Random(a.seed);d=Engine(a.rtl);stats=Counter();lat={};crc=(0,0)
    try:
        for baud in [9600,115200]:
            words=assemble_forward(echo_source(baud));dist=[]
            for i in range(a.rounds):
                val=i%256 if a.rounds>=256 else rng.randrange(256)
                value=uart_case(d,words,val,baud,rng,old=a.old,phase=rng.randint(0,120))
                if value is not None:dist.append(value)
                stats['echo_valid_input']+=1
            for bit in [0x00,0x55,0xaa,0xff]:
                uart_case(d,words,bit,baud,rng,stop=0,old=a.old);stats['bad_stop']+=1
            uart_case(d,words,0,baud,rng,absent=True,old=a.old);stats['absent']+=1
            if dist:lat['echo_'+str(baud)]=[min(dist),max(dist)]
        for rate in [100,400]:
            for baud in [9600,115200]:
                words=assemble_forward(sensor_source(rate,baud));dist=[]
                for i in range(a.rounds):
                    incoming=i%256 if a.rounds>=256 else rng.randrange(256)
                    reg=incoming^0x93
                    case=sensor_case(d,words,reg,incoming,rate,baud,stretch=rng.choice([0,17,150,487]),old=a.old)
                    if case is not None:dist.append(case)
                    stats['sensor_read_then_uart']+=1
                for n in [0,1,2]:
                    sensor_case(d,words,0x32,0x64,rate,baud,nack=n,old=a.old);stats['nack']+=1
                sensor_case(d,words,0x33,0x66,rate,baud,clamp=True,old=a.old);stats['stuck_at_stop']+=1
                if dist:lat[f'sensor_stop_to_uart_start_{rate}_{baud}']=[min(dist),max(dist)]
        out={'status':'pass','seed':a.seed,'old_illegal_A101_control':a.old,'scenarios':stats,
             'observed_latency_engine_ticks':lat,'total_engine_clocks':d.time,'host_commands_between_START_and_terminal':0}
        a.out.write_text(json.dumps(out,indent=2)+'\n'); print(out)
    finally:d.close()
if __name__=='__main__':main()
