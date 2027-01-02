#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Reproduce a tie audit after fill, extraction and timing are complete. No project writes."""
import argparse,datetime,fcntl,os,re,sys,time,subprocess
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from tie_audit import D,TOP,digest,save
def show(*args):
    print(datetime.datetime.now().astimezone().isoformat(timespec='seconds'),*args,flush=True)
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('label')
    parser.add_argument('directory',type=Path)
    if not __debug__:sys.exit('Enable assertions.')
    parser.add_argument('--workers',type=int,default=4)
    args=parser.parse_args()
    run=args.directory.resolve()
    tag=args.label
    if not re.fullmatch(r'[a-zA-Z0-9_-]+',tag) or args.workers<1 or args.workers>8:
        parser.error('Use a simple label and one to eight workers')
    scratch=D/'scratch'/tag
    scratch.mkdir(exist_ok=True,parents=True)
    out=D/'results'/tag
    if out.exists():
        parser.error('Results exist. Use a fresh label to preserve previous experiments.')
    lock=(scratch/'lock').open('w')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    w=run/'runs/wokwi'
    if not w.is_dir():parser.error('Expected the run directory containing runs/wokwi')
    patterns=['*-openroad-fillinsertion/state_out.json','*-openroad-fillinsertion/'+TOP+'.nl.v','*-openroad-rcx/state_out.json','*-openroad-rcx/nom/'+TOP+'.nom.spef',
              '*-openroad-rcx/nom/rcx.log','*-openroad-stapostpnr/state_out.json']
    expected=[list(w.glob(p)) for p in patterns]
    if not all(len(f)==1 and f[0].stat().st_size>0 for f in expected):
        raise RuntimeError('Incomplete extraction. Check input stage names and paths.')
    show(tag,'route and extraction complete')
    files=[f[0] for f in expected]
    snapshot=lambda:{str(p.relative_to(w)):digest(p) for p in files}
    old=snapshot()
    calls=[['tie_audit.py',tag,str(run)],
           ['transients.py',tag,'--workers',str(args.workers),'--modes','primary,matched,stress,guard,clocked,full'],
           ['report.py',tag],['examples.py',tag]]
    for call in calls:
        show(tag,'start',call[0])
        subprocess.run([sys.executable,'-B',*call],cwd=HERE,check=True)
    if old!=snapshot():raise RuntimeError('Routed inputs changed during audit')
    save(out/'reproduction.json',dict(label=tag,workers=args.workers,input_sha256=old,
         scripts={p.name:digest(p) for p in HERE.glob('*.py')},python=sys.version.split()[0],
         result_sha256={str(p.relative_to(out)):digest(p) for p in out.rglob('*') if p.is_file()}))
    import json
    info=json.loads((out/'summary.json').read_text())
    assert info['full_nominal_wires_SS'] and set(info['groups'])==set('123')
    assert all(d['all_nets']['low_Q_count']==0 and d['all_nets']['below_80pct_Q']==0
               for d in info['groups'].values())
    show(tag,'audit complete')
if __name__=='__main__':
    main()
