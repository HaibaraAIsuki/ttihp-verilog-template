"""Prove a supplied wrapper and reject intentionally broken guard variants."""
from pathlib import Path
import argparse,subprocess,shutil
ROOT=Path(__file__).resolve().parents[2]

def case(out,src,core,label,mutate=None):
    loc=out/label;loc.mkdir(parents=True,exist_ok=True)
    text=src.read_text()
    if mutate:
        old,new=mutate
        if text.count(old)!=1:raise ValueError(old)
        text=text.replace(old,new)
    (loc/'project.v').write_text(text)
    for f in (ROOT/'experiments/reset_guard/guard_properties.vh',core,ROOT/'src/ppe_sample_filter.v'):shutil.copyfile(f,loc/f.name)
    s=(ROOT/'formal/guard.sby').read_text().split('[files]')[0]+'[files]\nproject.v\nguard_properties.vh\nppe_engine.v\nppe_sample_filter.v\n'
    if mutate:s=s.replace('prove: mode prove','prove: mode bmc')
    (loc/'guard.sby').write_text(s)
    cmds=['sby','-f','guard.sby']+(['prove'] if mutate else [])
    with (loc/'check.log').open('w') as f:r=subprocess.run(cmds,cwd=loc,stdout=f,stderr=subprocess.STDOUT)
    log=(loc/'check.log').read_text()
    if mutate:
        if r.returncode!=2 or 'DONE (FAIL, rc=2)' not in log:raise RuntimeError(label)
        print(label,'counterexample found',flush=True)
    else:
        if r.returncode or log.count('DONE (PASS, rc=0)')!=2 or 'used but has no driver' in (loc/'guard_prove/model/design.log').read_text():
            raise RuntimeError(label)
        print(label,'unbounded safety and reachability PASS',flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('wrapper',type=Path);p.add_argument('out',type=Path);p.add_argument('--core',type=Path,default=ROOT/'experiments/forward/ppe_engine.v');a=p.parse_args()
    case(a.out,a.wrapper,a.core,'original')
    case(a.out,a.wrapper,a.core,'single-stage',('wire enabled = release_pipe[1];','wire enabled = release_pipe[0];'))
    case(a.out,a.wrapper,a.core,'synchronous-only',('posedge clk or negedge selected_reset_n','posedge clk'))
