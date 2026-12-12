# SPDX-License-Identifier: Apache-2.0
"""Only drive and observe pins of the complete RTL."""
import ctypes
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import build, here

def image(name, *programs):
    sources={p:(here/(p+'.ppe')).read_text() for p in programs}
    sources['mark']='DRIVE 1,1,1\nhold: JUMP hold'
    return build(name, sources, (here/(name+'.cpp')).read_text())

class Bench:
    def __init__(self, sequence, idle):
        lib=here.parent/'runs/v8plus/protocols/cplus/cplus.so'
        self.tick=ctypes.CDLL(str(lib)).tick
        tick=self.tick
        for _ in range(6):
            assert not tick(0,0,idle)&0xff00
        for _ in range(6):
            tick(1,0,idle)
        for x in sequence:
            v=tick(1,x,idle)
            assert not v&0xff00
        assert v>>16==0x51,hex(v)
        tick(1,64,idle)
        for i in range(300000):
            v=tick(1,0,idle)
            if (v>>16)&0x81==0x81:
                break
        else:
            raise AssertionError(('boot timeout',hex(v)))
        self.v=v
        self.t=0
