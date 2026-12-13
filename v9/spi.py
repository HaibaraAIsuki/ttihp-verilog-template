# SPDX-License-Identifier: Apache-2.0
"""External SPI mode 0 controller. All timing in 50 MHz ticks."""
import sys, random
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from bench import image, Bench

class Controller(Bench):
    def __init__(self, sequence, half):
        super().__init__(sequence,1)
        self.half=half
        self.worst=0
        self.level(1,35)

    def level(self,p,n):
        for k in range(n):
            self.t+=1
            self.v=self.tick(1,0,p)
            assert not self.v & 0xf700, hex(self.v)
            if self.v & 0x800 and self.first is None:
                self.first=self.t
        return (self.v>>3)&1 if self.v&0x800 else None

    def transfer(self,command,expect=None,cut=0):
        self.first=None
        self.level(0,32)
        bits=''.join(f'{c:08b}' for c in command)
        if cut:
            bits=bits[:cut]
        for b in bits:
            m=int(b)<<2
            assert self.level(m,self.half) is None, ('early',self.t)
            assert self.level(m|2,self.half) is None
        last=self.t
        if expect is not None:
            for i in range(8):
                got=self.level(0,self.half)
                assert got==(expect>>(7-i))&1,(command,i,got,expect,self.half,self.t)
                assert self.level(2,self.half)==got
            self.worst=max(self.worst,self.first-last)
        assert self.level(0,32) is None
        assert self.level(1,32) is None
        if expect is None:
            assert self.first is None

def exercise(seq,h,rounds):
    ctrl=Controller(seq,h)
    x=ctrl.transfer
    x([5],0)
    x([6],cut=7)
    x([5],0)
    x([6,0])
    x([5],0)
    x([6])
    x([5],2)
    x([3,1,0,0])
    x([3,0,4,0])
    x([255,255])
    x([5],2)
    x([4])
    x([5],0)
    for i in range(1,24):
        x([3,0,1],cut=i)
    rng=random.Random(9025)
    wel=0
    for i in range(rounds):
        if i%4==0:
            wel=rng.choice([0,2])
            x([4+wel])
            x([5],wel)
        a=i if i<4 else rng.randrange(4)
        x([3,0,a], [85,170,0,255][a])
    print('PASS SPI',h,'ticks/half',rounds,'reads, latest OE',ctrl.worst,'ticks after falling edge')

if __name__=='__main__':
    seq=image('eeprom','eeprom')
    for h in [250,50,25,20,18,16,14,12,10,8]:
        try:
            exercise(seq,h,128 if h==25 else 12)
        except AssertionError as failure:
            if h>=25:
                raise
            print('first failing overclock (not supported)',h,repr(failure))
            break
