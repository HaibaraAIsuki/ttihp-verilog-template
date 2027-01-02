#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Use the exact command stream and pin reference that ran on ACZ702."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

if not __debug__:
    raise SystemExit("Enable assertions")
root=Path(__file__).resolve().parents[2]
dest=Path(sys.argv[2]).resolve()
dest.mkdir(parents=True)
subprocess.run([sys.executable, '-IB', root/'verification/v10/monitor/generate.py',
                Path(sys.argv[1]).resolve()], cwd=dest, check=True)
meta=(root/'evidence/v10/monitor/golden.json').read_bytes()
assert (dest/'golden.json').read_bytes()==meta
for name,digest in json.loads(meta)['traces'].items():
    assert hashlib.sha256((dest/name).read_bytes()).hexdigest()==digest
levels=(dest/'levels.txt').read_text().splitlines()
sequence=(dest/'sequence.txt').read_text().splitlines()
assert len(levels)==len(sequence)==176792
with (dest/'vectors.hex').open('w') as fp:
    for a,b in zip(sequence,levels,strict=True):
        s=a.replace(' ','')+b
        assert len(s)==11 and 0<=int(s,16)<1<<41
        print(s,file=fp)
