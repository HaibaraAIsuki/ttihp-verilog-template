# SPDX-License-Identifier: Apache-2.0
"""Compare one optimized store sequence with the group trigger."""
import ctypes
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from build import build,here

def first_edges(root,seq):
    tick=ctypes.CDLL(str(root.resolve()/'runs/v8plus/protocols/cplus/cplus.so')).tick
    for _ in range(4): tick(0,0,0)
    for _ in range(4): tick(1,0,0)
    for x in seq: v=tick(1,x,0)
    assert v>>16==0x51
    tick(1,64,0)
    edges=[None]*4
    for i in range(20000):
        v=tick(1,0,0)
        for j in range(4):
            if v & (0x100<<j) and edges[j] is None:
                edges[j]=i
        if None not in edges: return edges
    raise AssertionError(hex(v))

preface='''extern "C" unsigned demo(unsigned){
 for(unsigned i=0;i<16;i++)io(0xc0+4*i)=i>=8 && i<12?0x100+64*(i-8):0;
 io(0x1c)=1;
 for(unsigned j=0;j<4;j++) if(Engine(j).load(pulse)!=Error::ok) return 1;
'''
if __name__=='__main__':
    control=Path(sys.argv[1])
    scripts={'back_to_back':'io(0x80)=0x50003;io(0x84)=0x50003;io(0x88)=0x50003;io(0x8c)=0x50003;',
             'group':'io(0x28)=15;io(0x2c)=1;'}
    for variant,body in scripts.items():
        client=preface+body+'for(;;){} }'
        seq=build(variant,{'pulse':'DRIVE 1,1,1\nDELAY 512\nEND'},client)
        if variant=='back_to_back':
            before=first_edges(control,seq)
            print('V8',variant,before,max(before)-min(before))
        edges=first_edges(here.parent,seq)
        print('V9',variant,edges,max(edges)-min(edges))
        if variant=='back_to_back':
            assert before==edges
        else:
            assert len(set(edges))==1
