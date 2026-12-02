"""Integrated per-lane filter tests in the cycle-accurate engine."""
import argparse
from collections import Counter
from pathlib import Path

from tools import programs
from experiments.v2.firmware import i2c_target_source, assemble
from verification.engine_sim import Engine, check_terminal
from verification.i2c_peer import i2c_transfer
from verification.peripheral_peers import I2CController


def noisy_i2c_target(d, mask, khz, phase, width, byte=0x5a):
    """Add one opposite-polarity SDA pulse on a data high phase after addressing."""
    d.load(assemble(i2c_target_source()), (mask<<4)|3)
    c=I2CController(d,khz)
    d.start()
    c.start()
    c.send(0xa4,True)
    for n in range(7,-1,-1):
        bit=(byte>>n)&1
        if n != 3:
            c.slot(bit)
        else:
            c.step(4)
            c.bus(0,bit)
            c.step(c.low-4)
            c.bus(1,bit)
            c.step(phase)
            c.bus(1,1-bit)
            c.step(width)
            c.bus(1,bit)
            c.step(c.high-phase-width)
            c.bus(0,bit)
    assert c.slot(1)==0
    c.stop()
    assert d.state>>24==2, 'target failed to finish the noisily received byte'
    return (d.state>>16)&255


def noisy_uart(d, mask, baud, phase, width, byte=0):
    """Inject a positive spike around the middle of data bit 4 of a zero byte."""
    d.load(programs.uart_rx(baud),mask<<4)
    bit=programs.bit_period(baud)
    d.pins(255);d.step(8);d.start();d.step(12)
    for n in range(10):
        val=1 if n==9 else 0 if n==0 else (byte>>(n-1))&1
        d.pins(255 if val else 253)
        if n != 5:
            d.step(bit)
        else:
            before=bit//2+phase
            d.step(before)
            d.pins(253 if val else 255)
            d.step(width)
            d.pins(255 if val else 253)
            d.step(bit-before-width)
    d.step(5)
    assert d.state>>24==2
    return (d.state>>16)&255


def false_free(d, mask, width):
    """A stuck-low SCL goes high very briefly. Did the controller begin driving?"""
    d.load(programs.i2c_write(),mask<<4|3)
    d.pins(254);d.step(10);d.start();d.step(10)
    d.pins(255);d.step(width);d.pins(254)
    seen=False
    end=d.time+3500
    while d.time<end and d.state>>24==1:
        d.step(min(600,end-d.time),watch=True)
        seen |= bool(d.state & 0x0300)
    check_terminal(d.state,fault=True)
    return seen


def check_reset(d):
    # First configure all filters. CLEAR invalidates the image and disables all
    # filters. A later waveform with the default mask must exhibit bypass timing.
    image=assemble('WAIT 1, 1, 100\nEND')
    for clear in (False,True):
        d.load(image,0xf0)
        d.pins(0);d.step(8);d.start();d.step(2)
        if clear: d.cmd(1)
        else: d.reset()
        assert d.state==0
        for w in image: d.cmd(2,w)
        d.length=len(image)
        d.start()
        d.pins(2);d.step(1);d.pins(0);d.step(10)
        check_terminal(d.state)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library',type=Path,default=Path('runs/verification/filter/engine.so'))
    args=parser.parse_args()
    d=Engine(args.library)
    totals=Counter()
    try:
        check_reset(d)
        totals['reset_or_clear_while_running']=2
        for khz in (100,400):
            for mask in (0,1,2,3):
                for phase in range(13):
                    for width in (1,2,3):
                        got=noisy_i2c_target(d,mask,khz,phase,width)
                        totals['i2c_sda_noise_frames']+=1
                        if mask&2:
                            assert got==0x5a
                        elif got!=0x5a:
                            assert got == 0x52
                            totals['i2c_unfiltered_corrupt']+=1
                for stretch in (0,505,506,507,508,509,510):
                    d.load(programs.i2c_read(khz=khz),mask<<4|3)
                    i2c_transfer(d,read=True,khz=khz,stretch_at=7,stretch=stretch,
                                 stretch_limit=506 if mask&1 else 509,graceful=True)
                    totals['i2c_stretch_boundary']+=1
        for mask in (0,1,2,3):
            for width in (1,2,3,4):
                started=false_free(d,mask,width)
                assert started == (not (mask&1) or width>=4), (started,mask,width)
                totals['i2c_false_free']+=1
        for baud in (9600,115200):
            for mask in (0,1,2,3):
                for phase in range(-8,9):
                    for width in (1,2,3):
                        got=noisy_uart(d,mask,baud,phase,width)
                        totals['uart_data_noise_frames']+=1
                        if mask&2:
                            assert got == 0
                        elif got:
                            assert got == 0x10
                            totals['uart_unfiltered_corrupt']+=1
        assert totals['uart_unfiltered_corrupt'] and totals['i2c_unfiltered_corrupt']
    finally: d.close()
    for k,n in totals.items(): print(k,n)
    print("PASS. Corrupt-byte counts above are expected unfiltered negative controls.")


if __name__=='__main__': main()
