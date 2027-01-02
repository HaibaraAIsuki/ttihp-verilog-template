#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Reconcile the archived V10 records on a clean source checkout."""
import argparse
import hashlib
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
IMPL = 'verification/implementation/'
GROUPS = ('source', 'rtl', 'board', 'release', 'selected', 'implementation')


def manifest():
    source = ROOT/'MANIFEST.sha256'
    assert source.read_bytes() == (ROOT/'SHA256SUMS').read_bytes()
    files = set()
    for line in source.read_text().splitlines():
        expected, name = line.split('  ', 1)
        path = ROOT/name
        assert path.resolve().is_relative_to(ROOT) and name not in files
        with path.open('rb') as f:
            assert hashlib.file_digest(f, 'sha256').hexdigest() == expected, name
        files.add(name)
    assert {'verification/audit.py', 'evidence/v10/comparison.csv', 'physical10/repair.tcl'} <= files
    print('PASS', len(files), 'project input and evidence digests', flush=True)


def run(path, *args):
    print('Checking', path, *args, flush=True)
    subprocess.run([sys.executable, '-IB', ROOT/path, *args], cwd=ROOT, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--only', choices=GROUPS, action='append', help='check a subset of record families')
    parser.add_argument('--replay', action='store_true', help='also replay pin, memory and formal checks, including the CPU loop queries')
    args = parser.parse_args()
    groups = args.only or GROUPS
    if 'source' in groups:
        manifest()
    if 'rtl' in groups:
        run('verification/review.py')
        if args.replay:
            run('verification/retirement/arguments/check.py')
            run('verification/retirement/sdk/check.py')
        run('verification/retirement/stalls/run.py', *(['--replay'] if args.replay else []))
        run('verification/retirement/ppe/check.py', *(['--replay'] if args.replay else []))
        run('verification/recovery/run.py', *(['--replay'] if args.replay else []))
        run('verification/recovery/direct.py')
        run('verification/cadence/run.py', *(['--replay','--symbolic'] if args.replay else []))
        run('verification/cadence/period.py', '--mixed', *(['--replay'] if args.replay else []))
        run('verification/cadence/period.py', *(['--replay'] if args.replay else []))
    if 'board' in groups:
        run('verification/retirement/encoding/check.py')
        for suite in ('board', 'monitor', 'gpio'):
            run(f'verification/v10/{suite}/check.py')
        result = subprocess.check_output(
            [sys.executable, '-IB', ROOT/'verification/v10/performance/check.py'], cwd=ROOT)
        assert result == (ROOT/'evidence/v10/performance/results.txt').read_bytes(), (
            'Decoded FPGA report differs from the recorded timing and throughput table')
        print(result.decode(), end='', flush=True)
        for suite in ('control', 'wait'):
            run(f'experiments/v10/{suite}/check.py')
    for layout in ('release', 'selected'):
        if layout in groups:
            run(IMPL+'turnoff.py', *(['--release'] if layout == 'release' else []))
            for suite in ('review', 'supplement', 'activity/wait_review',
                          'activity/grid_review', 'activity/phase_review'):
                run(IMPL+suite+'.py', *(['--release'] if layout == 'release' else []))
    if 'implementation' in groups:
        run(IMPL+'electrical.py')
        run(IMPL+'diodes.py')
        run(IMPL+'logic.py')
        run(IMPL+'frontend/run.py', *(['--replay'] if args.replay else []))
        run(IMPL+'activity/test_accounting.py')
        run(IMPL+'activity/pins.py')
        run(IMPL+'activity/ram_trace.py', *(['--replay'] if args.replay else []))
        run(IMPL+'compare.py', '--check', 'evidence/v10/comparison.csv')
        run('verification/initial/review.py', *(['--replay'] if args.replay else []))
    print('PASS record review for', ', '.join(groups), flush=True)


if __name__ == '__main__':
    if not __debug__:
        sys.exit('Enable assertions.')
    main()
