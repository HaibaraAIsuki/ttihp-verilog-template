#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Account for every antenna diode separately from functional fanout."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import runpy
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DATA = ROOT/'evidence/v10'
LOG = DATA/'diodes'
ELECTRICAL = runpy.run_path(str(HERE/'electrical.py'))
pins_for = ELECTRICAL['pins_for']
sha, load = ELECTRICAL['sha'], ELECTRICAL['load']
parse = runpy.run_path(str(HERE/'connectivity.py'))['parse']


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def build(project):
    family = ELECTRICAL['generation'](ELECTRICAL['rtl'](project))
    probes = pins_for(family)
    top = project/'runs/wokwi'
    files = {}
    for n in (47, 49, 58):
        files[n], = (top.glob(f'{n}-*/*.def'))
    nl, = top.glob('58-*/*.nl.v')
    cells, drivers, pins, loads = parse(files[47])
    detailed, wires, after, _ = parse(files[49])
    assert (cells, drivers, pins) == (detailed, wires, after)
    del detailed, wires, after, _
    final, sources, actual, last = parse(files[58])
    assert drivers == sources and keys_equal(loads, last)
    assert all(final[k] == v for k, v in cells.items())
    assert all(actual[k] == v for k, v in pins.items())
    extra = Counter(final[k][0] for k in final.keys()-cells.keys())
    assert all(re.fullmatch('antennanp|(?:fill|decap)_[0-9]+', k) for k in extra)
    assert all(final[k][0]=='antennanp' and p=='A' for k,p in actual.keys()-pins.keys())

    def count(parts, nets):
        return Counter(nets[c,'A'] for c,(t,_,_) in parts.items() if t=='antennanp')
    initial, routed = count(cells, pins), count(final, actual)
    assert sum(routed.values())-sum(initial.values()) == extra['antennanp']
    seen = {}
    for net, (cell, pin) in sorted(drivers.items()):
        name = f'{cell}/{pin}'
        if net in routed or name in probes:
            assert name not in seen
            seen[name] = [net, len(loads[net]), initial[net], routed[net]]
    return dict(generation=family, profile=ELECTRICAL['PROFILE'], script=sha(Path(__file__)),
                views={str(n):sha(p) for n,p in files.items()}, nl=sha(nl),
                components=[len(cells),len(final)], extra=dict(sorted(extra.items())),
                signals=len(drivers), terminals=len(pins), nets=seen,
                signal_digest=digest(sorted((c,p,net) for (c,p),net in pins.items()
                                            if c=='PIN' or cells[c][0]!='antennanp')),
                start=sum(initial.values()), end=sum(routed.values()))


def keys_equal(before, after):
    return before.keys()==after.keys() and all(sorted(before[k])==sorted(after[k]) for k in before)


def audit(name, item, linked, proof=None):
    family = ELECTRICAL['record_family'](name) if linked else item['generation']
    if family=='G1' or any(k in item for k in ('generation','profile','script')):
        assert item['generation']==family and item['profile']==ELECTRICAL['PROFILE']
        assert item['script']==sha(Path(__file__))
    probes = pins_for(family)
    if family!='release':
        assert set(probes) <= set(item['nets'])
    start = end = 0
    affected = {}
    for driver, (net, functional, old, total) in item['nets'].items():
        assert net and functional > 0 and 0 <= old <= total
        assert total or driver in probes
        start += old
        end += total
        if total and functional+total > 8:
            affected[driver] = functional+total
    assert start == item['start'] and end == item['end'] and end-start == item['extra']['antennanp']
    assert item['components'][1]-item['components'][0] == sum(item['extra'].values())
    assert item['terminals'] >= 2*item['signals'] > 50000
    assert all(re.fullmatch('[a-f0-9]{64}', s) for s in
               [*item['views'].values(), item['signal_digest'], item['nl']])
    if linked and name != 'release':
        if proof is None:
            proof = load(DATA/'electrical'/(name+'.json'))
        ELECTRICAL['check_record'](name,proof,ELECTRICAL['original_record']())
        netlist, = (h for k,h in proof['views'].items() if k.endswith('.nl.v'))
        assert item['nl']==netlist
        assert item['nl'] in proof['views'].values()
        for c in proof['corners'].values():
            for driver in probes:
                row = c['probes'][driver]
                assert item['nets'][driver][0:2] == [row['net'], row['loads']-row['diodes']]
                assert item['nets'][driver][3] == row['diodes']
            failures = {v['pin']: v['value'] for v in c['rules']['fanout']['failed']}
            assert failures == affected, (failures, affected)
    if linked and name in ('release','selected'):
        site = DATA/'physical'/name
        summary = load(site/'connectivity.json')
        assert not affected and summary['def_sha256']==item['views']['58']
        assert summary['components']==item['components'][1] and summary['protection_diodes']==end
        assert load(site/'layout.json')['views']['nl'] == item['nl']
    print(name, 'diodes before', start, 'additional', end-start, 'final', end,
          'loads over eight on protected nets', affected, flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--record', type=Path, help='project folder with a runs/wokwi directory')
    p.add_argument('--out', type=Path, help='new record in scratch space')
    args = p.parse_args()
    if args.record:
        assert args.out and not args.out.exists()
        item = build(args.record)
        audit(args.record.name, item, False)
        args.out.write_text(json.dumps(item, indent=2)+'\n')
        return
    assert not args.out
    keys = {f.stem for f in (DATA/'electrical').glob('*.json')} | {'release'}
    assert keys == {f.stem for f in LOG.glob('*.json')} and {'jhx1','selected'} <= keys
    for name in sorted(keys):
        audit(name, load(LOG/(name+'.json')), True)


if __name__ == '__main__':
    if not __debug__:
        sys.exit('Enable assertions.')
    main()
