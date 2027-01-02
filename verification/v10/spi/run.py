#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Test two real programs on a routed single PPE with asynchronous mode 0 inputs.

All edges are in integral ns. A rising core clock occurs at 10 + 20k ns.
All ten odd starting offsets and two chip-select lead times are covered.
Repeat the same sequence at deliberately failing settings as controls.
"""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import csv
import gzip
import hashlib
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PROGRAMS = ROOT/'programs/v10'
PERIODS = [(120,120), (100,100), (120,80), (140,80), (100,80), (120,60), (140,60), (80,80)]


def run(entry):
    name,lo,hi = entry
    f = out/'images'/name
    args = [str(out/'obj/Vsystem_spi'), str(f/'private.hex'), str(PROGRAMS/'rom.hex'),
            str(int(images[name]['ppe_crc'],16)), '98' if name=='fast' else '96', str(lo), str(hi)]
    raw = subprocess.check_output(args)
    path = out/f'{name}-{lo}-{hi}.csv.gz'
    path.write_bytes(gzip.compress(raw,mtime=0))
    cases = list(csv.DictReader(raw.decode('ascii').splitlines()))
    n = len(cases)
    assert n==11460
    assert Counter((int(r['phase_ns']),int(r['pre'])) for r in cases) == {
        (offset,pre):573 for offset in range(1,20,2) for pre in (32,33)}
    assert Counter(int(r['id']) for r in cases if r['kind']=='read') == {i:20 for i in range(256)}
    bad = Counter(r['kind'] for r in cases if int(r['error']))
    positive = (lo,hi) != (80,80) if name=='fast' else hi>=100
    if positive:
        assert not bad, (entry,bad)
    else:
        assert bad['read'] and sum(bad.values())<n, (entry,bad)
    assert not any(int(r['error'])&128 for r in cases)
    def peak(metric):
        return max(int(r[metric]) for r in cases)
    margin = lo-peak('transition_ns')
    if positive:
        assert margin>0
    return dict(image=name, low_ns=lo, high_ns=hi, cases=n, positive=positive, errors=sum(bad.values()),
                error_classes=bad, max_transition_ns=peak('transition_ns'),
                min_setup_sampled_ns=margin if positive else None,
                max_oe_after_abort_ns=peak('oe_after_cs_ns'),max_release_ns=peak('release_ns'),
                sha256=hashlib.sha256(raw).hexdigest())


if __name__ == '__main__':
    assert __debug__
    out = Path(sys.argv[1]).resolve()
    out.mkdir()
    with (out/'build.log').open('w') as log:
        subprocess.run([sys.executable, '-IB', PROGRAMS/'build.py',out/'images'],stdout=log,check=True)
        subprocess.run(['verilator','--cc','--exe','--build','-j','3','-DPPE_PORTABLE_RAM',
                        '--top-module','system_spi','-Wno-fatal','--Mdir',out/'obj',HERE/'system.sv',
                        *[ROOT/'src'/(f+'.v') for f in ['ppe_engine','ppe_sample_filter','router']],
                        HERE/'sweep.cpp'],stdout=log,stderr=subprocess.STDOUT,check=True)
    images = json.loads((out/'images/images.json').read_text())
    with ThreadPoolExecutor(3) as pool:
        rows = list(pool.map(run,[(v,l,h) for v in ('unrolled','fast') for l,h in PERIODS]))
    (out/'results.json').write_text(json.dumps(rows,sort_keys=True,indent=2)+'\n')
    for r in rows:
        print(r['image'],r['low_ns'],r['high_ns'],r['cases'],r['errors'],r['min_setup_sampled_ns'],
              'PASS' if r['positive'] else 'expected overrun')
    print('PASS',sum(r['cases'] for r in rows if r['positive']),'positive samples',
          sum(r['cases'] for r in rows if not r['positive']),'stress samples')
