# SPDX-License-Identifier: Apache-2.0
"""Compare all digital outputs, memory pins and next register values between
disabled and capable implementations of the revised engine in ordinary mode."""
import sys, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from extract_pair import run, extract, expose
root=Path(sys.argv[1])
out=Path(sys.argv[2])
out.mkdir()
for fn in ['ppe_engine.v','ppe_sample_filter.v','sram_bb.v']:
    src=(root/'src'/fn).read_text()
    (out/fn).write_text(src)
    if fn=='ppe_engine.v':
        assert src.count('parameter ENHANCED=1')==1
        (out/'standard.v').write_text(src.replace('parameter ENHANCED=1','parameter ENHANCED=0'))
modules=extract(out)
state=expose(modules['gold'])
ext=expose(modules['gate'])
assert sum(state.values())>=211 and sum(ext.values())==sum(state.values())+14 and state.items() <= ext.items()
# The standard configuration removes all enhancement state. Match common
# next-state bits and compare next profile against constant zero. Leave
# current guard and table history unconstrained, even in ordinary mode.
gold=modules['gold']
seq=1+max(b for w in gold['netnames'].values() for b in w['bits'] if isinstance(b,int))
for key in ext.keys()-state.keys():
    n='Q_'+key
    bits=list(range(seq,seq+ext[key]))
    seq+=ext[key]
    gold['ports'][n]={'direction':'input','bits':bits}
    gold['netnames'][n]={'hide_name':0,'bits':bits,'attributes':{}}
    n='D_'+key
    if key=='profile':
        gold['ports'][n]={'direction':'output','bits':['0']}
        gold['netnames'][n]={'hide_name':0,'bits':['0'],'attributes':{}}
    else:
        del modules['gate']['ports'][n]
assert 'profile' in ext
assert modules['gold']['ports'].keys()==modules['gate']['ports'].keys()
(out/'state.json').write_text(json.dumps(state,sort_keys=True,indent=2))
(out/'comb.json').write_text(json.dumps({'modules':modules}))
start="""
read_json comb.json
check -assert
miter -equiv -make_outputs -flatten gold gate compare
hierarchy -check -top compare
opt
check -assert
stat
"""
# Exhaust the complement of cmd_valid AND cmd==14 AND arg==B601. Cover all
# alternative arg values via one differing bit. Every case also shows mode remains off.
cases=['-set in_cmd_valid 0']
for port,value,width in [('cmd',14,4),('arg',0xb601,16)]:
    for b in range(width):
        cases.append(f'-set in_{port}[{b}] {1-((value>>b)&1)}')
checks=''.join(f'sat -verify -set in_Q_profile 0 {case} -prove trigger 0\n' for case in cases)
checks+='sat -falsify -set in_Q_profile 0 -set in_cmd_valid 1 -set in_cmd 14 -set in_arg 46593 -prove trigger 0 -show trigger,in_cmd_valid,in_cmd,in_arg\n'
r=run(out,'compare',start+checks)
assert r.count('no model found: SUCCESS!')==len(cases) and r.count('model found: FAIL!')==1
print('PASS ordinary-mode one-step equality, all outputs, memory controls and',sum(state.values()),'common next-state bits plus retained profile=0,',len(cases),'partitions. Matched current state and SRAM read data. Explicit profile selection distinguishes the engines.')
