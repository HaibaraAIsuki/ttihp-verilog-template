"""Compare raw-qualified and guarded wrappers for every settled binary state.

The invariant 'when raw is low, the second asynchronous stage is already
clear' is proved on arbitrary sampled clock traces by guard.sby. The SAT
comparison also proves that every genuine asynchronous clear forces that
invariant on the event, even from an arbitrary unpowered state.
"""
from pathlib import Path
import argparse,json,sys
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'formal'))
from routed_equivalence import TOP, MACRO, cut,sha,ys,require

def main(out):
    out=out.resolve();out.mkdir(parents=True,exist_ok=True)
    core=ROOT/'experiments/forward/ppe_engine.v';filt=ROOT/'src/ppe_sample_filter.v'
    vendor=ROOT/'test/sram_model'/f'{MACRO}.v'
    script=''
    for tag,wrapper in [('gold','experiments/reset_guard/project.v'),('gate','experiments/validity/raw_guard.v')]:
        script+=f'''read_verilog -DSYNTHESIS -DFUNCTIONAL -lib "{vendor}"
read_verilog "{ROOT/wrapper}" "{core}" "{filt}"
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
    ys(out,'prepare',script,60);_,names,n=cut(out)
    i=names['enabled'];pre=f'read_json "{out}/gold-cut.json"\nread_json "{out}/gate-cut.json"\nmiter -equiv -flatten -make_outputs -make_outcmp gold gate miter\nhierarchy -top miter\nopt_clean\n'
    cases=[('raw-high','-set in_rst_n 1 -set in_ena 1','trigger','0','-verify'),
           ('guard-low',f'-set in_CUT_STATE[{i}] 0','trigger','0','-verify'),
           ('either-side-can-differ-before-settling',f'-set in_CUT_STATE[{i}] 1 -set in_rst_n 0','trigger','0','-falsify')]
    for src in ('ena','rst_n'):
        for side in ('gold','gate'):
            cases.append(('instant-clear-'+src+'-'+side,'-set in_'+src+' 0',side+'_CUT_ASYNC_Q','0','-verify'))
    for name,which,signal,val,want in cases:
        log=ys(out,name,pre+f'sat -set-def-inputs {which} {want} -prove {signal} {val} -show {signal}\n',60).read_text()
        require(('no model found: SUCCESS!' if want=='-verify' else 'model found: FAIL!') in log,name)
    result={'match_all_states_if_raw_high_or_second_stage_low':True,'independent_actual_async_event_restores_condition':True,'state_bits':n,
            'unguarded_powerup_state_exception_witness':True,'core_sha256':sha(core),'wrappers':[sha(ROOT/x) for x in ['experiments/reset_guard/project.v','experiments/validity/raw_guard.v']]}
    (out/'results.json').write_text(json.dumps(result,indent=2)+'\n');print(result)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('out',type=Path);main(p.parse_args().out)
