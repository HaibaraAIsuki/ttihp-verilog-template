# SPDX-License-Identifier: Apache-2.0
"""Post-freeze surrogate. The independently selected challenge remains open."""
import random,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from bench import Bench, build, here

def parallel_image():
    return build('parallel',{x:(here/(x+'.ppe')).read_text() for x in ('parallel','lanes')},
                 (here/'parallel.cpp').read_text())

def exercise(seq,seed,total):
    dut=Bench(seq,255)
    rng=random.Random(seed)
    def pulse(d,stb,n):
        for _ in range(n):
            dut.t+=1
            dut.v=dut.tick(1,d,stb)
            assert dut.v&0xf100==0
            yield (dut.v>>16)&3
    def quiet(d,n):
        for x in pulse(d,1,n): assert x==1
    quiet(0,64)
    worst=0
    for i in range(total):
        byte=i if i<256 else rng.randrange(256)
        if i%7==0:
            # No request on a glitch shorter than the qualifier.
            assert all(x==1 for x in pulse(byte^0xff,0,rng.randint(1,5)))
            quiet(byte^255,540)
        quiet(byte,rng.randint(25,75))
        levels=list(pulse(byte,0,rng.randint(25,90)))
        busy=levels.index(3)
        worst=max(worst,busy)
        assert all(x==3 for x in levels[busy:])
        assert list(pulse(byte,1,25))==[3]*25
        # After hold, destroy the original data and issue a forbidden second strobe.
        change=rng.randrange(256)
        trace=list(pulse(change,0,35))+list(pulse(change,1,500))
        ack=[i for i,x in enumerate(trace) if not x&1]
        assert len(ack)==250 and ack==list(range(ack[0],ack[0]+250))
        assert trace[-1]==1 and trace.count(0)==1
        assert dut.v&0xff00==0x0e00
        echo=((dut.v>>18)&31)|((dut.v&14)<<4)
        assert echo==byte,(i,byte,echo)
    print('PASS parallel handshakes',total,'seed',seed,'worst sampled BUSY delay',worst,'ticks')

if __name__=='__main__':
    exercise(parallel_image(),int(sys.argv[1],0) if len(sys.argv)>1 else 904,512)
