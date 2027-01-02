#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check the state constraints for the actual flattened primitive gate network.

After one deselected edge, allow arbitrary SRAM data, arbitrarily timed
deselection, independent values of every falling-edge output, and even
unrestricted starts by the loader. Require that the recoded states and
synthesized read-address replicas are in the domain used by word.py.
"""
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from word import CPU, IDLE, bus, checked_cuts, digest, duplicates, read_ports, registers


def emit(g,base,dest):
    ix,ox=read_ports(base)
    wires={name:spec['bits'] for name,spec in g['netnames'].items()}
    all_regs,removed=registers(g,base)
    regs={k:p for k,p in all_regs.items() if p[0]!=removed}
    ni,no=len(ix),len(ox)

    def val(k):
        return f"gi[{ix[regs[k][0],'Q',0]}]"

    def vec(keys):
        return bus([val(k) for k in keys])

    def single(k):
        return val(wires[k][0])

    pins=[f'.i{j}(gi[{j}])' for j in range(ni)]+[f'.o{j}(go[{j}])' for j in range(no)]
    src=[f'module domains(input clk,input [{ni-1}:0] env, input between);',
         f'wire [{ni-1}:0] gi; wire [{no-1}:0] go; reg [{ni-1}:0] state;',
         'ppe netlist(' + ',\n'.join(pins)+');',
         'reg seen=0, active=0;',
         'wire selected = gi[%d] && gi[%d];'%(ix['PIN','ena',0],ix['PIN','rst_n',0]),
         'wire released = '+single('soc.go')+' && '+val(wires['release_pipe'][1])+' && !'+single('restart')+';']
    regpins=set()
    resets=set()
    free=[]
    for q,(name,c) in regs.items():
        i=ix[name,'Q',0]
        regpins.add(i)
        n=ox[name,'D',0]
        if c['type'].startswith('$_SDFF_N') or q==wires['soc.go'][0]:
            free.append(name)
            src.append(f'assign gi[{i}] = env[{i}];')
            continue
        assert c['type'].split('_')[2].startswith('P')
        expr=f'state[{i}]'
        if c['type']=='$_DFF_PN0_':
            assert q in wires['release_pipe'] and c['connections']['R']==wires['selected']
            resets.add(q)
            # A deselection pulse between samples can empty both synchronizer stages.
            expr=f'({expr} && selected && !between)'
        src.extend([f'assign gi[{i}] = {expr};',
                    f'always @(posedge clk) state[{i}] <= go[{n}] && go[{ox[name,"RESET_B",0]}];'])
    assert len(regpins)==3088 and resets==set(wires['release_pipe'])
    for idx in range(ni):
        if idx not in regpins:
            src.append(f'assign gi[{idx}] = env[{idx}];')
    src.extend(['always @(posedge clk) begin',
                ' if(!seen) assume(!selected);',' seen <= 1;',' active <= released;',
                ' if(seen) begin',
                '  assert($onehot('+vec(wires[CPU+'cpu_state'])+'));',
                '  assert($onehot('+vec(wires['soc.mac_io.state'])+'));',
                '  assert($onehot0('+vec(wires['soc.sel'][:3])+'));',
                '  if(active) assert($onehot('+vec(wires[CPU+'mem_wordsize'])+'));',
                '  if(!active) assert('+val(wires[CPU+'cpu_state'][1])+');'])
    idle = [k for key in IDLE for k in wires[CPU+key]]
    src.append('  if(!active) assert(!'+vec(idle)+');')
    for _,ary,sig in duplicates(wires):
        src.append('  assert('+vec(ary)+' == '+vec(wires[sig])+');')
    for key in ('cpu_state','mem_wordsize'):
        for k in wires[CPU+key]:
            src.append('  cover(active && '+val(k)+');')
    src+=[' end','end','endmodule']
    assert sum('assert(' in line for line in src)==12
    assert sum('cover(' in line for line in src)==10
    (dest/'domains.sv').write_text('\n'.join(src)+'\n')
    shutil.copyfile(base/'primitive.blif',dest/'primitive.blif')
    (dest/'domains.sby').write_text("""[tasks]
prove
reach
[options]
prove: mode prove
reach: mode cover
reach: depth 32
reach: vcd off
[engines]
prove: abc pdr
reach: smtbmc boolector
[script]
read_blif primitive.blif
read -formal -sv domains.sv
prep -top domains -flatten
reach: techmap t:$lut
reach: opt_clean
reach: rename -hide w:*
reach: opt_clean -purge
[files]
primitive.blif
domains.sv
""")
    return free


def main(src,base,dest):
    _,g=checked_cuts(src,base)
    dest.mkdir()
    free=emit(g,base,dest)
    cmd=['sby','-f','domains.sby']
    with (dest/'run.log').open('w') as log:
        subprocess.run(cmd,cwd=dest,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=900)
    prove=dest/'domains_prove/PASS'
    reach=dest/'domains_reach/PASS'
    assert 'engine_0 (abc pdr) returned PASS' in prove.read_text()
    hits=re.findall(r'reached cover statement .*? at domains.sv:(\d+).*? step (\d+)',reach.read_text())
    assert len(hits)==len(set(line for line,_ in hits))==10
    witnesses=[reach.parent/w for w in re.findall(r'cover trace: (engine_0/trace\d+\.yw)',reach.read_text())]
    assert witnesses and all(w.stat().st_size>0 for w in witnesses)
    evidence=[prove,reach,dest/'domains.sv',dest/'domains.sby',dest/'primitive.blif']+witnesses
    record=dict(capture=digest(src/'replay.json'),mapping=digest(base/'proof.json'),
                unconstrained=free,command=cmd,proof='abc pdr',assertions=12,
                assumptions=1,depth=32,covers=hits,
                evidence={str(p.relative_to(dest)):digest(p) for p in evidence})
    (dest/'proof.json').write_text(json.dumps(record,indent=2,sort_keys=True)+'\n')
    print('PASS 12 PDR invariants and 10 gate-state covers')


if __name__=='__main__':
    assert __debug__
    main(*(Path(p).resolve() for p in sys.argv[1:]))
