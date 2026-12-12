# SPDX-License-Identifier: Apache-2.0
"""Reboot at deliberately incomplete requests. SPI aborts recover under CS alone."""
from pathlib import Path
import random,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from live import Peers
from spi import Controller

def read_image(name):
    return [int(x,16) for x in Path('test/'+name+'.hex').read_text().splitlines()]

def discard(bus):
    for _ in range(5):
        assert not bus.tick(0,0,255)&0xffffff
    # No execution just from releasing reset or issuing GO before the seal.
    for ui in [0]*6+[64]+[0]*16:
        v=bus.tick(1,ui,255)
        assert v&0xff00==0
    assert v>>16==0x21

def serial():
    ctrl=Controller(read_image('eeprom'),25)
    rng=random.Random(914)
    for cut in range(1,33):
        ctrl.transfer([6])
        ctrl.level(0,25)
        cmd=0x03000100
        for i in range(cut):
            m=(cmd>>(31-i)&1)*4
            ctrl.level(m,rng.randrange(22,31))
            ctrl.level(m|2,rng.randrange(22,31))
        # CS can rise while the last clock is high or low.
        if cut%2: ctrl.level(0,24)
        assert ctrl.level(1,24) is None
        ctrl.transfer([5],2)
        ctrl.transfer([3,0,1],0xaa)
        ctrl.transfer([4])
        ctrl.transfer([5],0)
    ctrl.level(0,32)
    for b in '00000101':
        ctrl.level(int(b)*4,25)
        ctrl.level(int(b)*4+2,25)
    assert ctrl.level(0,25)==0
    discard(ctrl)
    Controller(read_image('eeprom'),25).transfer([5],0)
    print('PASS SPI CS cuts 1..32, reset driving MISO, lost WEL')

def registers():
    rng=random.Random(919)
    seq=read_image('target')
    for i in range(36):
        bus=Peers(seq,125,918+i)
        def skewed(level):
            bus.lo=rng.randrange(66,209)
            bus.hi=rng.randrange(42,176)
            return Peers.bit(bus,level)
        bus.bit=skewed
        assert bus.read(1)==0x60a0
        bus.write(2,0x3140)
        bus.write(3,0x7680)
        assert bus.read(2)==0x3140 and bus.read(3)==0x7680
        bus.start()
        if i>=18:
            bus.send(0x90)
            bus.send(i%4)
            bus.start(True)
        if i%18<9:
            for j in range(i%18):
                bus.bit((0x90>>(7-j))&1)
        else:
            bus.send(0x91)
            for j in range(i%18-9): bus.bit(1)
        discard(bus)
    print('PASS 36 I2C cuts, randomized low/high durations, reload and pre-seal GO')

if __name__=='__main__':
    serial()
    registers()
