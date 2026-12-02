"""Detect selected broken SRAM-enable implementations with two independent checks."""
from pathlib import Path
import subprocess
import sys
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'formal'))
from engine_vectors import Stimulus
from check_sram import models
import json


def replace_one(s,a,b):
    if s.count(a)!=1:raise ValueError(f'Missing unique source for {a}')
    return s.replace(a,b)


def run(cmd,log,expected=0):
    with log.open('w') as f:rc=subprocess.run(cmd,cwd=ROOT,stdout=f,stderr=subprocess.STDOUT).returncode
    if (rc==0)!=(expected==0):raise RuntimeError(f'Unexpected exit {rc}: {log}')
    return log.read_text()


def main():
    out=ROOT/'runs/engine/v5-mutations';out.mkdir(parents=True,exist_ok=True)
    src=(ROOT/'experiments/sram_idle/ppe_engine.v').read_text()
    opt='append_ok || launch || (running && fetch_changed)'
    mutants={'no_START_read':(opt,'append_ok || (running && fetch_changed)'),
        'ignore_address_bit7':('next_fetch != pc[7:0]','next_fetch[6:0] != pc[6:0]'),
        'skip_ready_WAIT':('running && fetch_changed','running && fetch_changed && op!=I_WAIT'),
        'extra_held_reads':(opt,'append_ok || launch || running')}
    vector=out/'directed.hex'
    with vector.open('w') as f:
        s=Stimulus(f,1203,7);s.tick(rst_n=0);s.tick(rst_n=0)
        s.load([0x2fff,0]);s.run(4)
        assert s.model.state=='done'
        im=[0]*130;im[1]=0x9081;im[129]=0x2fff
        s.load(im,start=False);s.tick(10,0x8101);s.tick(5,130);s.run(4)
        assert s.model.state=='fault' # fall-through after DRIVE exceeds active window
        s.load([0x3208,0x2fff,0],start=False);s.tick(5,3,pins=0)
        s.run(4,pins=0);s.run(8,pins=1);assert s.model.state=='done'
    vendor=models(ROOT/'test/sram_model')
    results={}
    for key in ['clean',*mutants]:
        d=out/key;d.mkdir(exist_ok=True);rtl=d/'ppe_engine.v'
        rtl.write_text(src if key=='clean' else replace_one(src,*mutants[key]))
        expected_fail=key not in ('clean','extra_held_reads')
        for variant in ('portable','vendor'):
            options=['-DPPE_PORTABLE_RAM'] if variant=='portable' else ['-DFUNCTIONAL',*vendor]
            sim=d/f'{variant}.vvp'
            run(['iverilog','-g2012','-DPPE_V3',*options,'-s','engine_trace_tb','-o',sim,ROOT/'formal/engine_trace_tb.sv',
                 rtl,ROOT/'src/ppe_sample_filter.v'],d/f'{variant}-compile.log')
            log=run(['vvp',sim,f'+vectors={vector}'],d/f'{variant}.log',1 if expected_fail else 0)
            if expected_fail and 'edge=' not in log:raise RuntimeError(f'Expected actual output mismatch: {d}')
            if not expected_fail and 'PASS' not in log:raise RuntimeError(f'Expected matching architecture: {d}')
        results[key]={'portable_and_vendor_trace':'output mismatch' if expected_fail else 'matches'}
        if key=='extra_held_reads':
            cmp=d/'eq'
            run([sys.executable,ROOT/'experiments/sram_idle/compare_core.py','--candidate',rtl,'--output',cmp],d/'activity-check.log',1)
            if 'proof did fail' not in (cmp/'step.log').read_text(): raise RuntimeError('Expected MEN SAT counterexample')
            results[key]['MEN_specification']='SAT counterexample'
        print(key,results[key])
    (out/'results.json').write_text(json.dumps(results,indent=2)+'\n')


if __name__=='__main__':main()
