# SPDX-License-Identifier: Apache-2.0
"""Flatten two versions of the same engine, keeping the synchronous SRAM interface."""
import sys, json, os, subprocess as sp
from pathlib import Path
os.environ['PATH']=str(Path.home()/'opt/oss-cad-suite/bin')+':'+os.environ['PATH']
os.environ.pop('ABC',None)
def run(out,name,script):
    (out/(name+'.ys')).write_text(script)
    sp.run(['yosys','-ql',name+'.log',name+'.ys'],cwd=out,check=True)
    return (out/(name+'.log')).read_text()

def extract(out):
    run(out,'extract','''
read_verilog sram_bb.v ppe_sample_filter.v standard.v
rename ppe_engine gold
read_verilog ppe_engine.v
rename ppe_engine gate
proc
flatten
select -assert-count 2 */c:sram
expose -evert */c:sram
opt_clean
check -assert
write_json flat.json
''')
    modules=json.loads((out/'flat.json').read_text())['modules']
    modules={k:modules[k] for k in ['gold','gate']}
    return modules

def expose(m):
    ports=m['ports']; wires=m['netnames']; cells=m['cells']; state={}
    for label,c in list(cells.items()):
        if c['type']!='$dff': continue
        q=c['connections']['Q']
        assert c['connections']['CLK']==ports['clk']['bits'] and int(c['parameters']['CLK_POLARITY'],2)==1
        names=[n for n,w in wires.items() if not w['hide_name'] and w['bits']==q]
        key='profile' if 'profile' in names else min(names,key=lambda n:(n.count('.'),n))
        assert key not in state
        state[key]=len(q)
        for p,d in [('Q','input'),('D','output')]:
            n=p+'_'+key
            assert n not in ports and n not in wires
            bits=c['connections'][p]
            ports[n]={'direction':d,'bits':bits}
            wires[n]={'hide_name':0,'bits':bits,'attributes':{}}
        del cells[label]
    assert len({x for n in state for x in ports['Q_'+n]['bits']})==sum(state.values())
    assert ports['sram.A_DOUT']['direction']=='input'
    assert all(ports['sram.'+p]['direction']=='output' for p in ['A_MEN','A_WEN','A_REN','A_ADDR','A_DIN'])
    return state
