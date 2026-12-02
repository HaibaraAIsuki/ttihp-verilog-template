"""Collect reproducible summaries from completed local protocol checks and GLS jobs."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re


def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        while chunk:=f.read(1024*1024):h.update(chunk)
    return h.hexdigest()


def collect(runroot):
    roots=('spi-formal','jtag-formal','uart-formal','i2c-clear-formal','i2c-clear-ledger',
           'i2c-frame-formal','i2c-reactive-revision','i2c-scripted-formal','echo-formal')
    artifacts={};formal={}
    for stem in roots:
        for f in sorted((runroot/stem).glob('*/*/config.sby')):
            path=f.parent;mode=path.name
            if mode not in ('bmc','cover'):continue
            status=path/'status';log=path/'logfile.txt'
            if not log.exists():continue
            if status.is_file():
                state,code,seconds=status.read_text().split()[:3]
                result=dict(outcome=state,returncode=int(code),wall_seconds=int(seconds))
            else:
                # A retained stopped run has no counterexample or PASS.
                tail=log.read_bytes()[-1200:].decode(errors='replace').splitlines()
                if not any('external termination' in x or 'terminating process' in x for x in tail):continue
                stamps=re.findall(r'(?m)^SBY\s+(\d+):(\d+):(\d+)',log.read_text())
                times=[int(h)*3600+int(m)*60+int(s) for h,m,s in stamps]
                result=dict(outcome='STOPPED',returncode=None,wall_seconds=(times[-1]-times[0])%86400 if times else None)
            cfg=f.read_text()
            depth=re.search(r'(?m)^depth\s+(\d+)',cfg)
            result['bound_steps']=int(depth[1]) if depth else None
            # Per-run copied sources retain the digest even when the current
            # checkout later updates the harness or tries a different solver.
            digest={}
            for q in sorted((path/'src').glob('*')):
                if q.is_file():
                    h=sha(q)
                    code=artifacts.setdefault(h,{'name':q.name,'bytes':q.stat().st_size})
                    digest[q.name]=h[:16]
            result['sources']=digest
            witness=list((path/'engine_0').glob('*.vcd'))
            if witness:result['witness_sha256']=sha(witness[0])
            formal[str(path.relative_to(runroot))]=result
    gl={}
    for p in sorted((runroot/'gl-variants').glob('*/report.json')):
        r=json.loads(p.read_text())
        gl[p.parent.name]={'netlist_sha256':r['netlist'],'simulator':r['version'],'replay_bench_sha256':r['bench'],
                           'trials':[{**t,'diagnosis':t['diagnosis'].split('gl_replay_tb.sv:')[-1] if 'FATAL' in t['diagnosis'] else t['diagnosis']} for t in r['traces']]}
    suites={}
    for segment in ('suite-combined/v4d','suite-v5/v5','suite-v6/v6'):
        path=runroot/segment/'summary.json'
        if path.is_file():
            r=json.loads(path.read_text())
            suites[r['revision']]={k:r[k] for k in ('rounds','rtl_sha256','tools','python')}
            suites[r['revision']]['checks']={x['name']:{k:x[k] for k in ('returncode','elapsed_seconds','log_sha256')} for x in r['checks']}
    comparison={}
    for version in ('v5','v6'):
        fp=runroot/f'resident-{version}/trace-sha256'
        if fp.is_file():
            comparison[version]={Path(fields[1]).name:fields[0] for line in fp.read_text().splitlines() if (fields:=line.split())}
    return {'created_utc':datetime.now(timezone.utc).isoformat(),
            'scope':'Local RTL, bounded formal and functional post-route GLS. See verification/README.md for allowed stimuli, mutations, known failed candidates and other limits. FAIL is a real counterexample to that exact harness/image. ERROR and STOPPED are inconclusive.',
            'suites':suites,'strict_public_trace_inputs_and_outputs':comparison,
            'routed_replays':gl,'formal':formal,'input_digest_dictionary':artifacts}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--runs',type=Path,default=Path('runs/verification'))
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();r=collect(a.runs)
    if not r['formal'] or not r['suites'] or not r['routed_replays']:
        raise SystemExit('local input records missing; no report written')
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(json.dumps(r,indent=2,sort_keys=True)+'\n')
    print(len(r['formal']),'formal run records,',len(r['routed_replays']),'routed netlist/simulator pairs,',len(r['suites']),'RTL suite summaries')
