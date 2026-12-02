"""Pin-level regressions for BRPIN/FAIL-based firmware on v2 or later engines."""
import argparse
from collections import Counter
from pathlib import Path
import random

from experiments.v2 import firmware as fw
from tools.programs import bit_period
from verification.engine_sim import Engine, check_terminal
from verification.i2c_peer import i2c_transfer
from verification.peripheral_peers import spi_external, i2c_external


def uart_rearm(d, baud, byte, glitches, rng):
    period = bit_period(baud)
    d.pins(255)
    d.step(4)
    d.start()
    d.step(2*period)  # exceeds legacy WAIT for both baud rates
    for _ in range(glitches):
        low = rng.randint(1,max(2,period//2-8))
        d.pins(0xfd)
        d.step(low)
        d.pins(255)
        d.step(period)
        assert d.state >> 24 == 1
    peer_period = (50_000_000/baud)*(1+rng.uniform(-0.02,0.02))
    phase = rng.random()
    bits = [0]+[byte>>n & 1 for n in range(8)]+[1]
    for n,b in enumerate(bits):
        d.pins(255 if b else 0xfd)
        d.step(round((n+1)*peer_period+phase)-round(n*peer_period+phase))
    check_terminal(d.state,byte)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library',type=Path,default=Path('runs/verification/v2/engine.so'))
    parser.add_argument('--rounds',type=int,default=256)
    parser.add_argument('--seed',type=int,default=0xcab1e5)
    args=parser.parse_args()
    if args.rounds < 1: parser.error('--rounds must be positive')
    rng=random.Random(args.seed)
    d=Engine(args.library)
    counts=Counter()
    worst_setup, max_release=2**30,0
    try:
        for baud in (9600,115200):
            d.load(fw.assemble(fw.uart_rearm_source(baud)))
            for i in range(args.rounds):
                uart_rearm(d,baud,i%256,i%5,rng)
                counts['uart_rearm_'+str(baud)]+=1
        for m in range(4):
            image=fw.assemble(fw.spi_target_source(m))
            d.load(image)
            for i in range(args.rounds):
                su,_=spi_external(d,m,i%256,rng.randrange(256),half=30,jitter=5,
                                  seed=rng.getrandbits(32),time_start=11+i%401)
                worst_setup=min(worst_setup,su)
                counts['spi_target_mode'+str(m)]+=1
            for edge in range(15):
                d.load(image)
                _,release=spi_external(d,m,0xa5,0x5a,cut=edge)
                max_release=max(max_release,release)
                counts['spi_target_short_cs']+=1
            for edge in (0,7,12):
                d.load(image)
                spi_external(d,m,0xa5,0x5a,cut=edge,stuck=True)
                counts['spi_target_stalled_abort']+=1
        for k in (100,400):
            for rd in (False,True):
                for i in range(args.rounds):
                    address=8+i%112
                    d.load(fw.assemble(fw.i2c_target_source(address,rd)),3)
                    wrong=rng.randrange(256)
                    if wrong==(address<<1|rd):
                        wrong ^= 1
                    i2c_external(d,address,rd,i%256,khz=k,seed=rng.getrandbits(32),jitter=15,
                                 wrong_first=wrong)
                    counts[f"i2c_target_{'read' if rd else 'write'}_{k}"]+=1
                for bad in (('no_stop',True),('nack_read',True)) if rd else (('no_stop',True),):
                    d.load(fw.assemble(fw.i2c_target_source(0x52,rd)),3)
                    i2c_external(d,0x52,rd,0xa5,khz=k,**dict([bad]))
                    counts['i2c_target_errors']+=1
                count=3 if rd else 2
                for ack in [-1]+list(range(count)):
                    d.load(fw.i2c_checked(rd,khz=k),3)
                    i2c_transfer(d,read=rd,khz=k,nack=ack,graceful=True,stretch_at=7,stretch=509)
                    counts['i2c_controller_stop']+=1
    finally:
        d.close()
    print(f"PASS seed={args.seed} comparisons={sum(counts.values())}")
    for label,count in counts.items():
        print(label,count)
    print(f"spi_target_min_miso_setup_ticks={worst_setup} max_early_cs_release_ticks={max_release}")


if __name__ == '__main__':
    main()
