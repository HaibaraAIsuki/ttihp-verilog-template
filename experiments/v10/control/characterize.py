#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Measure launch latency and replay the identical pin observer on ordinary engines."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import runpy
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BENCH = ROOT/'verification/v10'
EVIDENCE = ROOT/'evidence/v10'
BUILDER = runpy.run_path(str(HERE/'build.py'))
CANDIDATES = BUILDER['IMAGES']


def change(text, before, after, count=1):
    assert text.count(before) == count, before
    return text.replace(before, after)


def source(reference):
    src = reference.resolve()/'src'
    expected = json.loads((EVIDENCE/'board/manifest.json').read_text())['release']['rtl']
    assert len(expected) == 11
    for name, digest in expected.items():
        assert hashlib.sha256((src/name).read_bytes()).hexdigest() == digest, name
    return src


def launch(out, src, label, unroll):
    # Retain the passive observer. Only its expected program length changes.
    dest = out/f'{label}-{unroll}'
    dest.mkdir()
    length = CANDIDATES[label][1]
    text = (BENCH/'software/loader.sv').read_text()
    text = change(text, 'plain[0:117]', f'plain[0:{length-1}]')
    text = change(text, '?118:256', f'?{length}:256', 2)
    (dest/'loader.sv').write_text(text)
    BUILDER['build'](dest/'images/pair',label,unroll)
    variant = runpy.run_path(str(BENCH/'software/compare.py'))['variant']
    variant.__globals__['HERE'] = dest
    row, = variant('release', [], dest, src)
    assert row['mmio'] == 792 + 2*(length-118)
    return dict(label=label, unroll=unroll, words=length, **row)


def sweep(dest, src):
    # Use the same router, engine, timing, phase and command sequence as for V10.
    sv = change((BENCH/'spi/system.sv').read_text(), '.ENHANCED(1)', '.ENHANCED(0)')
    (dest/'system.sv').write_text(sv)
    cc = (BENCH/'spi/sweep.cpp').read_text()
    cc = change(cc, 'command(14,0xb601);', '')
    cc = change(cc, 'image.size()!=256', 'image.empty() || image.size()>256')
    cc = change(cc, '(addr<128 &&', '(addr<4 &&')
    (dest/'sweep.cpp').write_text(cc)
    with (dest/'build.log').open('w') as log:
        subprocess.run(['verilator', '--cc', '--exe', '--build', '-j', '2',
                        '-DPPE_PORTABLE_RAM', '--top-module', 'system_spi', '-Wno-fatal',
                        '--Mdir', dest/'obj', dest/'system.sv', src/'ppe_engine.v',
                        src/'ppe_sample_filter.v', src/'router.v', dest/'sweep.cpp'],
                       stdout=log, stderr=subprocess.STDOUT, check=True)
    base = ROOT/'programs/v10'
    fw = runpy.run_path(str(base/'build.py'))
    measurements = []
    for label in CANDIDATES:
        code = dest/f'{label}-8/images/pair'
        words = [int(w,16) for w in (code/'ordinary.hex').read_text().split()]
        crc = fw['crc'](words)
        for low, high in [(100,80),(120,80),(140,80),(140,100),(160,100),
                         (100,100),(120,120),(120,60),(140,60),(80,80)]:
            cmd = [dest/'obj/Vsystem_spi', code/'ordinary.hex', base/'rom.hex', str(crc),
                   str(len(words)-1), str(low), str(high)]
            raw = subprocess.check_output(cmd)
            (dest/f'{label}-{low}-{high}.csv').write_bytes(raw)
            rows = list(csv.DictReader(raw.decode().splitlines()))
            assert len(rows) == 11460
            bad = [r for r in rows if int(r['error'])]
            gap = low - max(int(r['transition_ns']) for r in rows)
            rec = dict(program=label, words=len(words), crc16=f'{crc:04x}', low_ns=low,
                       high_ns=high, trials=len(rows), errors=len(bad),
                       read_errors=sum(r['kind']=='read' for r in bad),
                       setup_ns=None if bad else gap,
                       max_enable_after_abort_ns=max(int(r['oe_after_cs_ns']) for r in rows),
                       max_release_ns=max(int(r['release_ns']) for r in rows),
                       sha256=hashlib.sha256(raw).hexdigest())
            measurements.append(rec)
            print(label, low, high, len(bad), rec['setup_ns'])
    assert [r['errors'] for r in measurements if r['program']=='original'][:5] == [405,210,35,0,0]
    assert [r['errors'] for r in measurements if r['program']=='tuned'][:5] == [195,0,0,0,0]
    assert [r['errors'] for r in measurements if r['program']=='dense'] == [0]*9+[380]
    return measurements


def main():
    if not __debug__:
        raise SystemExit('Assertions required')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--reference', type=Path, required=True)
    args = parser.parse_args()
    src = source(args.reference)
    out = args.output.resolve()
    out.mkdir()
    starts = [launch(out,src,label,k) for label in CANDIDATES for k in (8,16,32)]
    for label in CANDIDATES:
        rows = [r for r in starts if r['label']==label]
        assert len({r['mmio_sha256'] for r in rows}) == 1
        assert len({r['cycles'] for r in rows}) == 1
    with (EVIDENCE/'frontend/cycles.csv').open() as f:
        old, = [r for r in csv.DictReader(f) if r['core']=='release']
    assert all(str(starts[0][key]) == value for key, value in old.items())
    results = dict(launch=starts, phases=sweep(out,src))
    path = out/'control.json'
    path.write_text(json.dumps(results, indent=2)+'\n')
    previous = EVIDENCE/'control/control.json'
    if previous.exists():
        assert results == json.loads(previous.read_text())
    print('PASS nine loaders, 512 replies each and ordinary PPE phase replay')


if __name__ == '__main__':
    main()
