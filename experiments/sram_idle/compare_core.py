"""Prove that v5 changes only selected SRAM read enables in a complete v4d chip.

The common macro read word at a valid fetch is justified separately, for all
cycles, by the paired-read proof in sram_idle_properties.vh. This comparison
includes the actual Tiny Tapeout host and all of its state. No protocol or
particular firmware image is assumed.
"""
import argparse
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'formal'))
from routed_equivalence import TOP, MACRO, cut, run_exact, relational, sha, ys
import json


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--reference',type=Path,default=ROOT/'experiments/pad_release/ppe_engine.v')
    p.add_argument('--candidate',type=Path,default=ROOT/'experiments/sram_idle/ppe_engine.v')
    p.add_argument('--project',type=Path,default=ROOT/'experiments/v3/project.v')
    p.add_argument('--filter',type=Path,default=ROOT/'src/ppe_sample_filter.v')
    p.add_argument('--output',type=Path,default=ROOT/'runs/engine/v5-transition')
    a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    vendor=ROOT/'test/sram_model'/f'{MACRO}.v'
    script=''
    for tag,source in [('gold',a.reference),('gate',a.candidate)]:
        script+=f'''read_verilog -DFUNCTIONAL -DSYNTHESIS -lib "{vendor}"
read_verilog "{a.project.resolve()}" "{source.resolve()}" "{a.filter.resolve()}"
hierarchy -check -top {TOP}
proc
flatten
select -assert-count 1 t:{MACRO}
expose -evert c:engine.sram
select -assert-none t:{MACRO}
opt_clean
synth -top {TOP} -flatten -noabc -nofsm
splitnets
dffunmap
simplemap
delete t:$scopeinfo
opt_clean
rename {TOP} {tag}
write_json "{out}/{tag}.json"
design -reset
'''
    ys(out,'prepare',script,120)
    cuts,names,count=cut(out)
    # Mutate the GOLD OBSERVATION ONLY (never state). Its expected macro
    # enable is defined from the v4d macro pins, running bit and architectural
    # PC. No candidate signal or next_fetch logic is used by this expression.
    m=cuts['gold'];men='engine.sram.A_MEN'; old=m['ports'][men]['bits'][0]
    q=m['ports']['CUT_STATE']['bits']
    nxt=max(i for v in m['netnames'].values() for i in v['bits'] if isinstance(i,int))+1
    def logic(typ,*bits):
        nonlocal nxt
        oid=nxt;nxt+=1
        con={x:[b] for x,b in zip('AB',bits)};con['Y']=[oid]
        dirs={k:('output' if k=='Y' else 'input') for k in con}
        m['cells'][f'gpio_read_contract_{oid}']={'hide_name':1,'type':f'$_{typ}_','attributes':{},
            'parameters':{},'connections':con,'port_directions':dirs}
        return oid
    addr=m['ports']['engine.sram.A_ADDR']['bits']
    diffs=[logic('XOR',addr[i],q[names[f'engine.pc[{i}]']]) for i in range(8)]
    diff=diffs[0]
    for d in diffs[1:]:diff=logic('OR',diff,d)
    reason=logic('OR',diff,logic('NOT',q[names['engine.running']]))
    reason=logic('OR',reason,m['ports']['engine.sram.A_WEN']['bits'][0])
    changed=logic('AND',old,reason)
    m['ports'][men]['bits']=[changed];m['netnames'][men]['bits']=[changed]
    (out/'gold-cut.json').write_text(json.dumps({'modules':{'gold':m}}))
    run_exact(out,cuts,120,False)
    relational(out,cuts,names,count,120)
    (out/'results.json').write_text(json.dumps({'next_state_bits':count,'cut':'A_DOUT free and shared, all other macro pins observed',
        'only_allowed_change':'old MEN AND (write OR idle/launch OR address differs from current low PC)',
        'reference':sha(a.reference),'candidate':sha(a.candidate),'wrapper':sha(a.project),'filter':sha(a.filter)},indent=2)+'\n')
    print(f'PASS {count} state bits, public interface and every macro pin under the specified MEN transform.')


if __name__=='__main__':main()
