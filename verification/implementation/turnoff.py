#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Time a normal high-to-release event using the actual output registers."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import gzip
import hashlib
from itertools import product
import json
from pathlib import Path
import re
import shutil
import sys
import tempfile

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1]/'evidence/v10/physical'
DUTY = HERE/'duty'
CORNERS = list(json.loads((DUTY/'reference.json').read_text())['corners'])
VARIANTS = [(0, 0)] + list(product((-5, 5), repeat=2))
SIGNALS = ('oe', 'out')
KINDS = ('min', 'max')
PERIOD = 20_000_000  # femtoseconds
FIELDS = ('high_pct', 'corner', 'r_pct', 'c_pct', 'bit', 'oe_min_fs', 'oe_max_fs',
          'out_min_fs', 'out_max_fs', 'gap_min_fs', 'gap_max_fs')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def settings(r, c):
    return list(product(range(45, 56) if r == c == 0 else (45, 55), CORNERS))


def control(field, bit):
    return f'soc.ports.gate[{bit}]' if field == 'oe' else f'soc.ports.mapped[{bit+8}]'


def commands(sources):
    body = ['set sta_report_default_digits 9',
            'if {![check_setup -verbose]} {error "Setup check failed"}']
    for i, field, kind in product(range(8), SIGNALS, KINDS):
        name = sources[f'uio_{field}[{i}]']
        body += [f'puts "CHECK {i} {field} {kind}"',
                 f'report_checks -from [get_pins {name}/CLK] -fall_to [get_ports {{uio_{field}[{i}]}}] '
                 f'-path_delay {kind} -group_path_count 1 -sort_by_slack -digits 9 '
                 '-fields {net cap slew fanout} -format full_clock_expanded']
    return '\n'.join(body+['puts "DUTY COMPLETE"', ''])


def parse(path, sources, high, corner, r, c, cycles):
    with gzip.open(path, 'rt') as f:
        parts = f.read().split('CHECK ')
    assert len(parts) == 33 and 'DUTY COMPLETE' in parts[-1]
    measured = {}
    for key, part in zip(product(range(8), SIGNALS, KINDS), parts[1:], strict=True):
        i, field, kind = key
        assert part.startswith(f'{i} {field} {kind}\n')
        pin = f'uio_{field}[{i}]'
        reg = sources[pin]
        assert part.count('Startpoint:') == part.count('Endpoint:') == 1
        assert f"Startpoint: {reg} (rising edge-triggered flip-flop clocked by clk')" in part
        assert f'Endpoint: {pin} (output port clocked by clk)' in part
        assert f'Path Type: {kind}' in part and 'slack (MET)' in part
        assert f' v {reg}/Q (sg13cmos5l_dfrbpq_' in part
        launch, = re.findall(r"([0-9.]+)\s+clock clk' \(rise edge\)", part)
        assert abs(float(launch) - high/5) < 1e-6
        value, = re.findall(r'([0-9.]+) v '+re.escape(pin)+r' \(out\)', part)
        arrival, = re.findall(r'^\s*([0-9.]+)\s+data arrival time$', part, re.M)
        assert arrival == value
        measured[key] = round((float(value) - high/5)*1e6)
    result = []
    for i in range(8):
        a, b, x, y = [measured[i, field, kind] for field, kind in product(SIGNALS, KINDS)]
        result.append(dict(zip(FIELDS, [high, corner, r, c, i, a, b, x, y,
                                        cycles*PERIOD+x-b, cycles*PERIOD+y-a], strict=True)))
    return result


def binding():
    return {p.name: sha(p) for p in [Path(__file__), DUTY/'sweep.py', DUTY/'cross_rc.py',
                                    DUTY/'checks.tcl', DUTY/'reference.json']}


def collect(local, dest, old, jobs):
    sys.path.insert(0, str(DUTY))
    import sweep
    from cross_rc import scale
    dest.mkdir(parents=True)
    assert local not in dest.parents and sweep.PDK not in dest.parents
    stage, = local.glob('runs/wokwi/*-openroad-rcx/nom/*.spef')
    net, = local.glob('runs/wokwi/*-openroad-fillinsertion/*.nl.v')
    _, nl = sweep.prepare(local, dest/'ref', sweep.PDK)
    regs = re.findall(r'sg13cmos5l_dfrbpq_[12]\s+(\S+)\s*\([^;]*?\.Q\(\s*\\?([^ )]+)', nl)
    rev = {wire: name for name, wire in regs}
    assert len(regs) == len(rev) == (3056 if old else 3088)
    sources = {f'uio_{k}[{j}]': rev[control(k, j)] for j, k in product(range(8), SIGNALS)}
    assert len(set(sources.values())) == 16
    assert all(re.fullmatch(r'_\d+_', v) for v in sources.values())
    main = commands(sources)
    summary = dict(scripts=binding(), netlist=sha(net), spef=sha(stage),
                   event="falling data and OE", old=old, shifts=int(not old), sources=sources,
                   tcl=hashlib.sha256(main.encode()).hexdigest(), variants={})
    rows = []
    for r, c in VARIANTS:
        with tempfile.TemporaryDirectory(dir=dest) as tmp:
            trial, source, parasitics = dest/'ref', local, stage
            if (r, c) != (0, 0):
                trial = dest/f'r{r}c{c}'
                source = Path(tmp)
                ff = source/net.relative_to(local)
                ff.parent.mkdir(parents=True)
                shutil.copyfile(net, ff)
                parasitics = source/stage.relative_to(local)
                parasitics.parent.mkdir(parents=True)
                scale(stage, parasitics, 1+r/100, 1+c/100)
            summary['variants'][f'{r},{c}'] = sha(parasitics)
            def time_view(item):
                high, corner = item
                path = trial/f'{high}-{corner}'
                if trial != dest/'ref':
                    shutil.copytree(dest/'ref'/path.name, path)
                tcl = path/'run.tcl'
                header = tcl.read_text().split('set sta_report_default_digits')[0]
                assert 'read_spef' in header and 'read_sdc' in header
                tcl.write_text(header+main)
                sweep.replay(source, trial, sweep.PDK, item)
                return parse(path/'sta.log.gz', sources, high, corner, r, c, int(not old))
            with ThreadPoolExecutor(jobs) as pool:
                for view in pool.map(time_view, settings(r, c)):
                    rows.extend(view)
    assert sha(stage) == summary['spef'] and sha(net) == summary['netlist']
    sweep.table(dest/'turnoff.csv', rows)
    summary['table'] = sha(dest/'turnoff.csv')
    summary['worst'] = analyze(rows, old)
    sweep.save(dest/'turnoff.json', summary)


def analyze(rows, old):
    expected = {(h, k, r, c, bit) for r, c in VARIANTS for h, k in settings(r, c) for bit in range(8)}
    actual = {tuple(z[k] for k in FIELDS[:5]) for z in rows}
    assert actual == expected and len(rows) == len(expected) == 456
    for row in rows:
        a, b, x, y, lo, hi = [row[k] for k in FIELDS[5:]]
        assert 0 < a <= b < 10_000_000 and 0 < x <= y < 10_000_000
        delta = 0 if old else PERIOD
        assert lo == delta+x-b <= hi == delta+y-a
        if not old:
            assert lo > 0
    minimum = min(rows, key=lambda z: z['gap_min_fs'])
    # A separate loose envelope mixes the fastest data arrival and
    # slowest OE arrival of this pin, even across different PVT cases.
    wide = []
    for i in range(8):
        data = [z for z in rows if z['bit'] == i]
        gap = delta+min(z['out_min_fs'] for z in data)-max(z['oe_max_fs'] for z in data)
        assert gap <= min(z['gap_min_fs'] for z in data)
        wide.append(gap)
    nom = [z for z in rows if z['r_pct'] == z['c_pct'] == 0]
    assert len(nom) == 264
    if not old:
        assert min(wide) > 0
    return dict(minimum=minimum, nominal_fs=min(z['gap_min_fs'] for z in nom),
                early_possible=sum(z['gap_min_fs'] < 0 for z in rows),
                data_first=sum(z['gap_max_fs'] < 0 for z in rows), cross_view_fs=wide)


def load(p):
    return json.loads(p.read_bytes())


def check(folder, old, linked):
    record = load(folder/'turnoff.json')
    assert record['old'] is old and record['shifts'] == int(not old)
    assert record['scripts'] == binding()
    assert record['variants']['0,0'] == record['spef']
    assert set(record['variants']) == {f'{r},{c}' for r,c in VARIANTS}
    assert len(set(record['variants'].values())) == 5
    assert record['tcl'] == hashlib.sha256(commands(record['sources']).encode()).hexdigest()
    assert record['table'] == sha(folder/'turnoff.csv')
    with (folder/'turnoff.csv').open() as f:
        table = csv.DictReader(f)
        assert tuple(table.fieldnames) == FIELDS
        rows = [{k: (v if k == 'corner' else int(v)) for k, v in row.items()} for row in table]
    worst = analyze(rows, old)
    assert worst == record['worst']
    if linked:
        evidence = BASE/('release' if old else 'selected')
        inputs = load(evidence/'duty/sources.json')['sha256']
        assert set(inputs.values()) == {record['netlist'], record['spef']}
        assert load(evidence/'layout.json')['views']['nl'] == record['netlist']
        with (evidence/'duty/outputs.csv').open() as f:
            refs = [x for x in csv.DictReader(f) if x['check']=='setup' and x['end'].startswith('uio_')]
        assert len(refs) == 33*16
        assert set(record['sources']) == {r['end'] for r in refs}
        for row in refs:
            field, i = re.fullmatch(r'uio_(out|oe)\[(\d)\]', row['end']).groups()
            assert row['start'] == control(field, int(i))
            assert record['sources'][row['end']]+'/Q' == row['start_pin']
    print('PASS', '2+2' if old else 'V10', '57 views, 456 release windows, minimum fs',
          worst['minimum']['gap_min_fs'], 'nominal', worst['nominal_fs'], 'cross-view',
          min(worst['cross_view_fs']), 'possible / strictly earlier data',
          worst['early_possible'], worst['data_first'])


if __name__ == '__main__':
    if not __debug__:
        sys.exit('Enable assertions')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--release', action='store_true')
    parser.add_argument('--jobs', type=int, choices=(1,2,3), default=2)
    parser.add_argument('--capture', type=Path, nargs=2, metavar=('LAYOUT', 'OUT'))
    args = parser.parse_args()
    path = BASE/('release' if args.release else 'selected')/'turnoff'
    if args.capture:
        src, path = [v.resolve() for v in args.capture]
        collect(src, path, args.release, args.jobs)
    check(path, args.release, not args.capture)
