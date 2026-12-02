#!/usr/bin/env python3
"""Run frozen board tests until a UTC timestamp, preserving each checkpoint."""
import argparse
from contextlib import closing
from datetime import datetime,timezone
import hashlib
import json
import os
from pathlib import Path
import random
import shutil
import subprocess
import sys
import time

sys.dont_write_bytecode=True
from link import LabLink, ROOT


def utc(): return datetime.now(timezone.utc).isoformat(timespec='seconds')

def safe():
    with closing(LabLink()) as link:
        link.ir(2)
        data=link.words([0x80000000,0])
        if data[1]!=0x50504532: raise RuntimeError('unknown fixture; skipping output command')
        link.words([0x10000000,0x70000000])
        return hex(link.words([0x80000001,0])[1])


def freeze(out):
    dst=out/'source'
    files=list((ROOT/'fpga').glob('*.py'))+list((ROOT/'tools').glob('*.py'))
    files += [ROOT/'experiments/receiver/jtag.py']
    for version in ('v2','v3','v4','v4b','forward'):
        path=ROOT/'experiments'/version/'firmware.py'
        if path.exists(): files += [path]
    files.extend((ROOT/'programs'/'showcase').glob('*'))
    manifest={}
    for f in files:
        rel=f.relative_to(ROOT)
        target=dst/rel
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(f,target)
        manifest[str(rel)]=hashlib.sha256(target.read_bytes()).hexdigest()
    (out/'scripts.sha256.json').write_text(json.dumps(manifest,indent=2)+'\n')
    return dst


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--bit',required=True,type=Path)
    p.add_argument('--out',required=True,type=Path)
    p.add_argument('--until',required=True,help='ISO-8601 UTC timestamp')
    p.add_argument('--seed',type=lambda x:int(x,0),default=0x702)
    p.add_argument('--revision',type=int,choices=(3,4),default=3)
    p.add_argument('--load',action='store_true',help='Reconfigure the volatile PL before the first epoch')
    p.add_argument('--groups',nargs='+',default=['asynchronous','continuous','fifo','mixed','targets','i2c','spi','jtag','uart','pulse','disturb'])
    args=p.parse_args()
    end=datetime.fromisoformat(args.until.replace('Z','+00:00'))
    if end.tzinfo is None: p.error('--until needs a timezone')
    if end.timestamp()<=time.time():p.error('deadline has passed')
    out=args.out.resolve(); bit=args.bit.resolve()
    out.mkdir(exist_ok=False,parents=True); root=freeze(out); rng=random.Random(args.seed)
    bit_hash=hashlib.sha256(bit.read_bytes()).hexdigest()
    env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1')
    checkpoints=(out/'epochs.ndjson').open('w',buffering=1)
    stats=dict(started=utc(),until=end.isoformat(),seed=args.seed,passed=0,failed=0,
               epochs=0,bit=str(bit),bit_sha256=bit_hash,groups=args.groups)
    if (bit.parent/'sources.sha256').exists(): shutil.copyfile(bit.parent/'sources.sha256',out/'rtl.sha256')
    try:
        while end.timestamp()-time.time()>90:
            if (out/'STOP_AFTER_EPOCH').exists(): stats['paused_for_fixture_change']=True; break
            n=stats['epochs']; d=out/f'epoch{n:04}'
            seed=rng.getrandbits(32); groups=args.groups[:]; rng.shuffle(groups)
            # Correctness checks dominate; select varied suite order and volume.
            count=(4,8,12,16)[n%4]
            cmd=[sys.executable,'-B',str(root/'fpga/campaign.py'),'--revision',str(args.revision),'--out',str(d),'--random',str(count),
                 '--seed',hex(seed),'--suites',*groups]
            if n==0 and args.load: cmd+=['--bit',str(bit)]
            entry=dict(epoch=n,seed=seed,random=count,suites=groups,start=utc(),bit_sha256=bit_hash)
            try:
                with (out/f'epoch{n:04}.log').open('w') as log:
                    proc=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,env=env,
                                     timeout=min(150,end.timestamp()-time.time()))
                summary=json.loads((d/'summary.json').read_text())
                entry.update(end=utc(),passed=summary['passed'],failed=summary['failed'],rc=proc.returncode,
                             evidence_sha256=hashlib.sha256((d/'tests.ndjson').read_bytes()).hexdigest())
            except Exception as exc:
                entry.update(end=utc(),passed=0,failed=1,exception=repr(exc))
            stats['epochs']+=1; stats['passed']+=entry['passed']; stats['failed']+=entry['failed']
            checkpoints.write(json.dumps(entry,separators=(',',':'))+'\n')
            (out/'summary.json').write_text(json.dumps(stats,indent=2)+'\n')
            print(n,entry['end'],entry['passed'],entry['failed'],flush=True)
            if entry['failed'] or entry.get('rc',1)!=0:
                stats['stopped_on_error']=True; break
    finally:
        stats['stopped']=utc()
        stats['deselected_status_result']=safe()
        (out/'summary.json').write_text(json.dumps(stats,indent=2)+'\n')
    return int(bool(stats['failed']))


if __name__=='__main__': raise SystemExit(main())
