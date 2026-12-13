# SPDX-License-Identifier: Apache-2.0
"""Capture compact full-pin replay vectors after checking protocol semantics."""
from pathlib import Path
from itertools import groupby
import sys,shutil
sys.path.insert(0,str(Path(__file__).resolve().parent))
from bench import image,here,Bench
from parallel import parallel_image
from live import Peers
from spi import Controller

def capture(bus,name,exercise):
    trace=[]
    tick=bus.tick
    def record(reset,ui,pads):
        v=tick(reset,ui,pads)
        assert reset
        trace.append((ui,pads,v))
        return v
    bus.tick=record
    exercise(bus)
    test=here.parent/'test'
    shutil.copyfile(here/'build'/name/'boot.hex',test/(name+'.hex'))
    with (test/(name+'.vec')).open('w') as f:
        print(bus.t-len(trace),file=f)
        for (ui,pads,v),rows in groupby(trace):
            print(sum(1 for row in rows),f'{ui:02x} {pads:02x} {v:06x}',file=f)

def combined(c):
    c.warmup()
    assert c.read(1)==0x60a0
    c.write(3,0x5530)
    assert c.read(3)==0x5530
    c.control=16
    c.level(1,1,5300)
    assert c.read(0)==c.history[-1][1]
    c.check_uart()

def serial(c):
    for cmd,v in (([6],None),([5],2),([3,0,0],85),([3,0,1],170),([4],None),([5],0)):
        c.transfer(cmd,v)

def handshake(c):
    for byte in (0x81,0x37,0x5a):
        levels=[]
        for count,pads in ((28,1),(26,0),(550,1)):
            for _ in range(count):
                c.t+=1
                v=c.tick(1,byte,pads)
                levels.append((v>>16)&3)
        assert levels.count(0)+levels.count(2)==250
        assert levels[-1]==1 and (((v>>18)&31)|((v&14)<<4))==byte

if __name__=='__main__':
    capture(Controller(image('eeprom','eeprom'),25),'eeprom',serial)
    capture(Peers(image('target','target','poller','uart'),125,901,warm=False),'target',combined)
    capture(Bench(parallel_image(),255),'parallel',handshake)
