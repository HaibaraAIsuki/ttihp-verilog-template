"""Run the pin-level regression with one command and write a digest report."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import sys
import time


ROOT=Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--revision',choices=['v3','v4c','v4d','v5','v6'],default='v4d')
    p.add_argument('--rounds',type=int,default=256)
    p.add_argument('--out',type=Path,default=Path('runs/verification/suite'))
    args=p.parse_args()
    if args.rounds<1: p.error('--rounds must be positive')
    out=(args.out/args.revision).resolve();out.mkdir(parents=True,exist_ok=True)
    core=ROOT/'experiments'/dict(v3='v3',v4c='sram_c',v4d='pad_release',v5='sram_idle',v6='forward')[args.revision]/'ppe_engine.v'
    wrapper=ROOT/'experiments/v3/project.v'
    report={'revision':args.revision,'rounds':args.rounds,
            'utc':datetime.now(timezone.utc).isoformat(),'python':platform.python_version(),
            'rtl_sha256':{str(f.relative_to(ROOT)):sha(f) for f in [core,wrapper,ROOT/'experiments/filter/ppe_sample_filter.v']},
            'tools':{},'checks':[]}
    for tool,flag in [('verilator','--version'),('c++','--version')]:
        report['tools'][tool]=subprocess.check_output([tool,flag],text=True).splitlines()[0]
    reportfile=out/'summary.json'
    def run(name,*cmd):
        print('Running',name,flush=True)
        start=time.monotonic()
        cmd=[str(x) for x in cmd]
        with (out/(name+'.log')).open('w') as log:
            r=subprocess.run(cmd,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT)
        text=(out/(name+'.log')).read_text()
        report['checks'].append({'name':name,'command':cmd,'returncode':r.returncode,
            'elapsed_seconds':round(time.monotonic()-start,3),'log_sha256':sha(out/(name+'.log')),
            'summary':[l for l in text.splitlines() if l.startswith(('PASS','OK','Ran ','spi_target_min_'))]})
        reportfile.write_text(json.dumps(report,indent=2)+'\n')
        if r.returncode:
            sys.exit(f'{name} failed, see {out/(name+".log")}')
    py=[sys.executable,'-B','-m']
    run('assembler',*py,'unittest','-v','verification.test_assembler')
    run('compile-engine','bash','verification/build_engine.sh',out/'engine',core)
    lib=out/'engine/engine.so'; top=out/'top/top.so'
    for name,mod in [('wire','verification.protocols'),('peripheral','verification.candidate_protocols'),
                     ('onewire','verification.onewire_peer')]:
        run(name,*py,mod,'--library',lib,'--rounds',args.rounds)
    if args.revision=='v3':
        # The v4d hardware itself protects two of these deliberately unsafe v3 endings.
        run('mutations',*py,'verification.mutations','--library',lib)
    if args.revision!='v3':
        run('i2c-bus-clear',*py,'verification.i2c_recovery','--library',lib)
        run('jtag-timing',*py,'verification.jtag_margin','--library',lib)
        if args.revision in ('v4d','v5','v6'):
            run('offline-workbench',*py,'verification.workbench','--library',lib,'--rounds',args.rounds,'--isa','v6' if args.revision=='v6' else 'v5')
    run('compile-top','bash','verification/build_top.sh',out/'top',core,wrapper)
    run('host-onewire',*py,'verification.onewire_host','--library',top)
    run('host-jtag',*py,'verification.jtag_idcode','--library',top,'--rounds',args.rounds)
    if args.revision!='v3':
        run('resident-system',*py,'verification.resident_system','--library',top)
        if args.revision=='v6':run('autonomous-system',*py,'verification.autonomous_system','--library',top)
    print('PASS. Report and per-check logs:',reportfile)


if __name__=='__main__':main()
