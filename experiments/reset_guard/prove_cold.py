"""Prove the actual source and routed length counter zero after a cold reset.

Pass the output directory from formal/routed_equivalence.py. This model allows
all initial flops to have independent *binary* values on both sides. Four-state
GLS must be run separately to detect reconvergent X-pessimism.
"""
import argparse,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'formal'))
from routed_equivalence import ys,require

def run(out):
    m=json.loads((out/'state-map.json').read_text())
    ids=[next(r['i'] for r in m if r['name']==f'engine.length[{b}]') for b in range(9)]
    n=len(m)
    def vec(s):return '{'+','.join(f'{s}[{i}]' for i in reversed(ids))+'}'
    src=(out/'relation.v').read_text().replace('output bad_init,',
        'input [15:0] third_g, input [15:0] third_h, output first_may_be_nonzero, output second_nonzero, output third_nonzero, output initially_different, output bad_init,')
    public=json.loads((out/'gold-cut.json').read_text())['modules']['gold']['ports']
    third_inputs=[k for k in public if public[k]['direction']=='input' and k not in ('CUT_STATE','engine.sram.A_DOUT','rst_n')]
    for k in third_inputs:
        src=src.replace('output bad_init,',f"input [{len(public[k]['bits'])-1}:0] third_{k}, output bad_init,")
    body='\n'.join(x for x in src.splitlines() if x.startswith(('gold rg2(','gate rh2(')))
    require(len(body.splitlines())==2,'missing second transition')
    body=(body.replace('rg2','rg3').replace('rh2','rh3').replace('r2g','r3g').replace('r2h','r3h')
          .replace('r1g','r2g').replace('r1h','r2h').replace('mem2g','third_g').replace('mem2h','third_h'))
    for k in third_inputs:body=body.replace('reset2_'+k,'third_'+k)
    gates=f'wire [{n-1}:0] r3g,r3h;\n'+body+'\n'
    for step,name in [(1,'first_may_be_nonzero'),(2,'second_nonzero'),(3,'third_nonzero')]:
        gates+=f'assign {name}=|{vec("r"+str(step)+"g")} || |{vec("r"+str(step)+"h")};\n'
    gates+=f'assign initially_different=({vec("qg")}!={vec("qh")});\n'
    (out/'cold.v').write_text(src.replace('endmodule',gates+'endmodule'))
    pre=f'read_json "{out}/gold-cut.json"\nread_json "{out}/gate-cut.json"\nread_verilog "{out}/cold.v"\nprep -top relational -flatten\n'
    d={}
    for k in ['first_may_be_nonzero','second_nonzero','third_nonzero','initially_different']:
        log=ys(out,'cold_'+k,pre+f'sat -set-def-inputs -prove {k} 0 -show {k}\n',60)
        s=log.read_text();d[k]='SAT' if 'model found: FAIL!' in s else 'UNSAT' if 'no model found: SUCCESS!' in s else None
    require(d['second_nonzero']=='UNSAT' and d['third_nonzero']=='UNSAT' and d['initially_different']=='SAT',str(d))
    (out/'cold.json').write_text(json.dumps(d,indent=2)+'\n');print(d)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('proof',type=Path);run(p.parse_args().proof.resolve())
