#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Decode both board builds and optionally repeat the digital test."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

if not __debug__:
    raise SystemExit('Assertions required')
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
ARCHIVE=ROOT/'evidence/v10/board'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--reference',type=Path,help='checkout with the release src/ directory')
    cli.add_argument('--edges',type=Path,help='edges output from verification/v10/run.sh for RTL replay')
    args=cli.parse_args()
    meta=json.loads((ARCHIVE/'manifest.json').read_text())
    assert (meta['order_seed'],meta['clock_hz'],meta['test_cases'])==(100403,50000000,32)
    with tempfile.TemporaryDirectory() as tmp:
        out=Path(tmp)
        builds=out/'images'
        if args.edges:
            subprocess.run(['python3','-IB',HERE/'images.py',args.edges.resolve(),builds],check=True)
            assert json.loads((builds/'images.json').read_text())==meta['images']
        for name,mode in [('release','reference'),('v10','edge')]:
            record=meta[name]
            assert len(record['rtl'])==11 and record['nextpnr_mhz']>50
            rtl=ROOT/'src' if name=='v10' else args.reference.resolve()/'src' if args.reference else None
            if rtl:
                for fname,sig in record['rtl'].items():
                    assert digest(rtl/fname)==sig
            for fname in ['board.v','taps.ys']:
                assert digest(HERE/fname)==record['digests'][fname]
            reports={k:ARCHIVE/f'{name}-{k}.txt' for k in ['sim','smoke','series']}
            for key,path in reports.items():
                assert digest(path)==record[key]
            if args.edges:
                for f in ['boot.hex','crc.hex']:
                    assert digest(builds/f)==record['digests'][f]
            if args.edges and rtl:
                sim=out/name
                with sim.open('w') as stream:
                    subprocess.run(['bash',HERE/'simulate.sh',rtl,builds],stdout=stream,check=True)
                reports['sim']=sim
            subprocess.run(['python3','-IB',HERE/'reports.py',mode,reports['sim'],
                            '--smoke',reports['smoke'],'--series',reports['series'],
                            '--out',out/f'{mode}.json'],check=True)


if __name__=='__main__':
    main()
