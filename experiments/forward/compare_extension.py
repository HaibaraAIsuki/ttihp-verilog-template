"""Verify the optional A101 update against the unchanged V5 instruction set.

An independent combinational adapter translates exactly one shared read word
into an existing V5 TXIMM whose immediate is pre-edge RX. The routed-equivalence
transition checker then proves every state, every input, every macro port and
every output. A second check directly compares both unmodified decoders on all
cycles outside a genuine A101 retirement.
"""
import argparse, copy, json, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'formal'))
from routed_equivalence import TOP, MACRO, cut, run_exact, relational, ys, sha, require

PROBE='''    // Observer inserted ONLY in this generated verification copy.
    (* keep *) wire f_forward_retire_probe = rst_n && !fault && running &&
        !host_action && !clearing && !parking && !selecting &&
        pc<length && pc>={1'b0,base} && pc<={1'b0,last} && insn==16'ha101;
'''


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--reference',type=Path,default=ROOT/'experiments/sram_idle/ppe_engine.v')
    p.add_argument('--candidate',type=Path,default=ROOT/'experiments/forward/ppe_engine.v')
    p.add_argument('--project',type=Path,default=ROOT/'experiments/v3/project.v')
    p.add_argument('--filter',type=Path,default=ROOT/'src/ppe_sample_filter.v')
    p.add_argument('--output',type=Path,default=ROOT/'runs/engine/v6-transition')
    a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    vendor=ROOT/'test/sram_model'/f'{MACRO}.v';script=''
    for tag,src in [('gold',a.reference),('gate',a.candidate)]:
        txt=src.read_text()
        require(txt.count('endmodule')==1,'Ambiguous engine interface')
        observer=out/f'{tag}-with-observer.v';observer.write_text(txt.replace('endmodule',PROBE+'endmodule'))
        script+=f'''read_verilog -DFUNCTIONAL -DSYNTHESIS -lib "{vendor}"
read_verilog "{a.project.resolve()}" "{observer}" "{a.filter.resolve()}"
hierarchy -check -top {TOP}
proc
flatten
select -assert-count 1 t:{MACRO}
expose -evert c:engine.sram
select -assert-none t:{MACRO}
select -assert-count 1 w:engine.f_forward_retire_probe
expose w:engine.f_forward_retire_probe
cd {TOP}
rename \\engine.f_forward_retire_probe A101_RETIRE
cd ..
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
    ys(out,'prepare',script,120);cuts,indices,n=cut(out)
    raw=f'''read_json "{out}/gold-cut.json"
read_json "{out}/gate-cut.json"
miter -equiv -flatten -make_outputs -make_outcmp gold gate miter
hierarchy -top miter
opt_clean
'''
    for name,query,want in [
            ('unchanged_when_not_retired','-set gold_A101_RETIRE 0 -verify -prove trigger 0','no model found: SUCCESS!'),
            ('identical_eligibility','-verify -prove cmp_A101_RETIRE 1','no model found: SUCCESS!'),
            ('distinct_when_retired','-set gold_A101_RETIRE 1 -falsify -prove trigger 0','model found: FAIL!')]:
        log=ys(out,name,raw+f'sat -set-def-inputs {query} -show trigger\n',120)
        require(want in log.read_text(),f'Missing SAT outcome for {name}')
    # Drop the observation port on both sides. Rewriting the gold data word
    # changes its instrumentation's decode: that flag is outside the DUT.
    for side,m in cuts.items():
        del m['ports']['A101_RETIRE']
        if side=='gate':(out/'gate-cut.json').write_text(json.dumps({'modules':{side:m}}))
    m=cuts['gold'];key='engine.sram.A_DOUT';old=m['ports'][key]['bits']
    maximum=max(i for v in m['netnames'].values() for i in v['bits'] if isinstance(i,int));nxt=maximum+1
    fresh=list(range(nxt,nxt+16));nxt+=16
    def primitive(typ,ports,output=None):
        nonlocal nxt
        y=output
        if y is None:y=nxt;nxt+=1
        ports={k:[v] for k,v in ports.items()};ports['Y']=[y]
        m['cells'][f'independent_forward_adapter_{y}']={'hide_name':1,'type':f'$_{typ}_','parameters':{},'attributes':{},
            'port_directions':{k:'output' if k=='Y' else 'input' for k in ports},'connections':ports}
        return y
    match='1'
    for i,b in enumerate(fresh):
        if not (0xa101>>i)&1:b=primitive('NOT',{'A':b})
        match=primitive('AND',{'A':match,'B':b})
    state=m['ports']['CUT_STATE']['bits']
    for i,y in enumerate(old):
        imm=state[indices[f'engine.rx[{i}]']] if i<8 else str((0xa000>>i)&1)
        primitive('MUX',{'A':fresh[i],'B':imm,'S':match},y)
    m['ports'][key]['bits']=fresh;m['netnames'][key]['bits']=fresh
    (out/'gold-cut.json').write_text(json.dumps({'modules':{'gold':m}}))
    run_exact(out,cuts,120,False)
    relational(out,cuts,indices,n,120)
    (out/'results.json').write_text(json.dumps({'state_bits':n,'unchanged_except_genuine_A101_retirement':True,
        'reference_rule':'A101 behaves like A0xx where xx is the pre-edge receive byte',
        'unconstrained_source_word':True,'reachable_difference_witness':'see forward_engine.sby covers',
        'independent_reset_and_FIFO_relation':True,'reference_sha256':sha(a.reference),'candidate_sha256':sha(a.candidate)},indent=2)+'\n')
    print(f'PASS all {n} next-state bits, host outputs and SRAM ports against independent pre-edge RX→TXIMM translation. Direct raw decoders identical outside an actual A101 retirement.')


if __name__=='__main__':main()
