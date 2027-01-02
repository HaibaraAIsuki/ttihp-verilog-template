#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Extract the GO-to-FIRE interval from the audited service workload."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[3]
E=ROOT/'evidence/v10'
GO=8209


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def program(mode):
    if mode=='strong':
        rows=json.loads((E/'control/control.json').read_bytes())['launch']
        row,=(v for v in rows if v['label']=='dense' and v['unroll']==32)
        assert row['words']==205 and row['launch']==10744
    else:
        core,img={'release':('release','pair'),'compatible':('selected','pair'),
                  'matched':('selected','fast')}[mode]
        with (E/'frontend/cycles.csv').open() as f:
            row,=(r for r in csv.DictReader(f) if r['core']==core and r['image']==img)
        assert int(row['launch'])==(9917 if img=='fast' else 9294)
    return dict(active_cycles=int(row['launch']),boot=row['boot_sha256'],requests=int(row['requests']),
                mmio=int(row['mmio']),sequence=row['mmio_sha256'])


def make(source,target):
    target.mkdir(parents=True)
    w=json.loads((source/'workload.json').read_bytes())
    mode=w['mode']
    assert w['profile']=='peak'
    event=program(mode)
    assert w['boot']==event['boot']
    assert sha(source/'vectors.hex')==w['vectors']
    rows=(source/'vectors.hex').read_text().splitlines()
    assert len(rows)==w['samples'] and rows[GO-1]=='14000510000' and rows[GO]=='14902c00000'
    fire=GO+event['active_cycles']
    assert fire<w['first']
    assert all(row.startswith('14902') and row.endswith('0000') for row in rows[GO:fire+1])
    assert all(len(row)==11 for row in rows)
    # Vector j changes the external inputs after rising edge j. GO
    # is accepted at edge 8209. Measure edges 8210 through FIRE inclusive.
    (target/'vectors.hex').write_text('\n'.join(rows[:fire+1])+'\n')
    data=dict(mode=mode,profile=w['profile'],phase='launch',parent=w['vectors'],
              samples=fire+1,first=GO+1,fire=fire,groups=0,bytes=0,releases=0,
              vectors=sha(target/'vectors.hex'),**event)
    (target/'workload.json').write_text(json.dumps(data,indent=2)+'\n')
    print('Launch',mode,GO,fire,event['active_cycles'],'clocks',event['mmio'],'MMIO')


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Enable assertions.')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('workload',type=Path)
    p.add_argument('output',type=Path)
    args=p.parse_args()
    make(args.workload,args.output)
