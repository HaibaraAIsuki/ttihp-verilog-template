#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Independently decode six GPIO wires and optionally recreate the digital comparator."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile

if not __debug__:
    raise SystemExit('Assertions required')
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
ARCHIVE=ROOT/'evidence/v10/monitor'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def measurements(measured):
    raw=ARCHIVE/'events.txt'
    assert sha(raw)==measured['raw']
    events=[tuple(map(int,s.split()[1:])) for s in raw.read_text().splitlines() if s.startswith('EVENT ')]
    assert events[0]==(0,24) and events[-1][1]==24 and len(events)==measured['events']==4098
    reports=[]
    seq=[]
    start=None
    for (a,prev),(t,b) in zip(events,events[1:]):
        assert a<t and 0<=b<64
        if b&16 and not prev&16:
            if b&32:
                assert not seq
                start=t
            assert start is not None
            seq.append(b&15)
            if len(seq)==32:
                data=''.join(format(n,'x') for n in reversed(seq))
                reports.append([start,t-start,data])
                seq=[]
                start=None
    assert not seq and reports==measured['reports'] and not measured['missing']
    assert len(reports)==64
    assert all(data==measured['monitor'] and 155000000<length<170000000 for _,length,data in reports)
    print('PASS 64 copies of the same 128-bit monitor word',measured['monitor'])


def replay(tmp,suite,measured,golden):
    subprocess.run(['python3','-IB',HERE/'generate.py',suite],cwd=tmp,check=True)
    assert sha(tmp/'golden.json')==measured['ref']
    for file,digest in golden['traces'].items():
        assert sha(tmp/file)==digest
    reg=0x11aa9988
    n=0
    with (tmp/'sequence.txt').open() as stimuli, (tmp/'levels.txt').open() as observations:
        for stimulus,levels in zip(stimuli,observations,strict=True):
            _,ui,_=stimulus.split()
            n+=1
            reg=(((reg<<6)|(reg>>26))&0xffffffff)^int(ui+levels.strip(),16)
    assert n==golden['stimulus_cycles']==176792 and golden['nibbles']==98352
    word=f"5a{reg:08x}{n:05x}{golden['nibbles']:05x}000ffffffb61"
    assert word==measured['monitor']
    subprocess.run(['iverilog','-g2012','-s','check','-DSIM','-DPPE_PORTABLE_RAM',
                    '-o','test.vvp',*sorted(ROOT.glob('src/*.v')),HERE/'board.v',HERE/'check.sv'],
                   cwd=tmp,check=True)
    for extra,expect in [([],word),(['+corrupt'],word[:20]+'001'+word[23:])]:
        text=subprocess.check_output(['vvp','-N','test.vvp',*extra],cwd=tmp,text=True)
        assert re.findall('SIM PASS monitor=([0-9a-f]+)',text)==[expect]
    print('PASS RTL, cycle comparison and one-bit negative control')


def main():
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument('--edges',type=Path,help='recreate from the edges/ artifact of verification/v10/run.sh')
    suite=args.parse_args().edges
    meta=json.loads((ARCHIVE/'inputs.json').read_text())
    assert len(meta['rtl'])==11
    for file,digest in meta['rtl'].items():
        assert sha(ROOT/'src'/file)==digest
    assert sha(HERE/'board.v')==meta['board'] and sha(HERE/'board.xdc')==meta['pin_map']
    measured=json.loads((ARCHIVE/'physical.json').read_text())
    assert sha(ARCHIVE/'golden.json')==measured['ref']
    measurements(measured)
    if suite:
        with tempfile.TemporaryDirectory() as tmp:
            replay(Path(tmp),suite.resolve(),measured,json.loads((ARCHIVE/'golden.json').read_text()))


if __name__=='__main__':
    main()
