"""Measure digital receive timing margins with continuous back-to-back traffic."""
import argparse
from collections import Counter
from pathlib import Path
import math
from tools.programs import uart_rx
from verification.engine_sim import Engine


def pair(d,byte,baud,ppm,phase,jitter):
    period=50_000_000/baud*(1+ppm/1e6)
    # Model a sender's fractional edge times. The second frame starts as soon
    # as the first stop bit ends. A late stop sample cannot hide in idle.
    d.pins(255);d.step(5);d.start();d.step(5)
    first=[0]+[(byte>>i)&1 for i in range(8)]+[1]
    second=[0,0,1]
    times=[math.ceil(phase+i*period+(jitter*(1 if i%2 else -1) if i else 0))
           for i in range(len(first+second)+1)]
    for i,high in enumerate(first+second):
        d.pins(255 if high else 253)
        d.step(times[i+1]-times[i])
    state=d.state
    if state>>24!=2:
        return 'frame_fault'
    return 'ok' if (state>>16)&255==byte else 'wrong_byte'


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--library',type=Path,default=Path('runs/verification/v3/engine.so'))
    p.add_argument('--phases',type=int,default=4)
    p.add_argument('--full',action='store_true',help='all 256 bytes at each non-target ppm point')
    args=p.parse_args()
    d=Engine(args.library)
    try:
        for baud in (9600,115200):
            image=uart_rx(baud)
            print('baud ppm byte_phase_jitter_cases valid fault wrong')
            for ppm in (-60000,-55000,-50000,-45000,-40000,-20000,0,20000,40000,45000,50000,55000,60000):
                c=Counter()
                n=range(256) if abs(ppm)<=20000 or args.full else (0,1,0x55,0xaa,0x80,0xff)
                # The nonzero jitter toggles the implied edge time by ±2 clocks,
                # giving an extra independent distortion of up to 4 clocks per bit.
                for b in n:
                    for ph in range(args.phases):
                        for jitter in (0,2):
                            d.load(image)
                            outcome=pair(d,b,baud,ppm,(ph+0.5)/args.phases,jitter)
                            c[outcome]+=1
                assert c['ok']==sum(c.values()) if abs(ppm)<=20000 else True
                if abs(ppm)==60000: assert c['wrong_byte']+c['frame_fault']>0
                print(baud,ppm,sum(c.values()),c['ok'],c['frame_fault'],c['wrong_byte'],flush=True)
    finally:d.close()
    print('PASS project ±2% period targets and deliberately out-of-budget controls')


if __name__=='__main__':main()
