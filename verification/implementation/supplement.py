#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Review the saved SPICE, activity and propagation records without an EDA installation."""
import argparse
import hashlib
from itertools import product
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from activity.accounting import reconcile
from review import CORNERS, REFERENCE, ROOT, close, digest, read, table

SIDES = ('fast', 'typ', 'slow')
PROFILES = ('peak','reserve')


def identity(root):
    key = read(root/'layout.json')
    raw = read(root/'original.json')
    files = {k: v for k,v in raw.items() if k.endswith('.spef')}
    spef, = files.values()
    nk = key['views']['nl']
    assert nk in raw.values() and len(raw) == 10
    assert {spef,nk} == set(read(root/'duty/sources.json')['sha256'].values())
    return nk, spef


def reset(root):
    netlist, spef = identity(root)
    folder = root/'reset'
    summary = read(folder/'summary.json')
    extraction = read(folder/'extraction.json')
    record = read(folder/'reproduction.json')
    for script,h in record['scripts'].items():
        assert digest(HERE/'reset'/script) == h
    for path in folder.iterdir():
        if path.name == 'reproduction.json':
            continue
        data = path.read_bytes()
        if path.suffix == '.csv':
            data = data.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
        assert hashlib.sha256(data).hexdigest() == record['result_sha256'][path.name]
    assert extraction['netlist_sha256'] == netlist and extraction['spef_sha256'] == spef
    assert {netlist, spef} <= set(record['input_sha256'].values())
    nets = extraction['direct_reset_nets']
    graph = read(root/'connectivity.json')
    assert sum(extraction['master_counts'].values()) == graph['tied_reset_sinks']
    assert summary['full_nominal_wires_SS'] and summary['runs']['full'] == nets
    full = table(folder/'full.csv', nets)
    assert len({r['net'] for r in full}) == nets
    assert all(r['pvt'] == 'ss' and r['scenario'] == 'coupling' and
               float(r['aggressor_edge_ps']) == 20 and float(r['CC_multiplier']) == 1 and
               r['simulated_loads'] == r['physical_loads'] for r in full)
    limits = table(folder/'clock_boundary.csv', 27)
    assert all(float(r['first_edge_3ns_min_Q_VDD']) >= 0.8 for r in limits)
    for key in ('1','2','3'):
        group = summary['groups'][key]
        wires = group['all_nets']
        rows = [r for r in full if r['physical_loads'] == key]
        assert len(rows) == graph['reset_ties_by_loads'][key] == wires['trials']
        assert wires['sinks'] == len(rows)*int(key)
        assert group['clocked']['misses'] == 0
        assert wires['below_80pct_Q'] == wires['low_Q_count'] == 0
        assert group['clamp']['low_Q_count'] > 0
        assert min(float(r['min_q_ratio']) for r in rows) >= 0.8
        close(min(float(r['min_q_ratio']) for r in rows),wires['min_Q_VDD'])
        close(min(float(r['min_rst_ratio']) for r in rows),wires['min_reset_VDD'])
        grid = [r for r in limits if r['loads'] == key]
        assert len(grid) == 9 and all(int(r['trials']) == 13 for r in grid)
        assert sum(int(r['failures']) for r in grid) == group['startup']['guard_misses']
        close(max(float(r['first_followed_by_only_passes_ns']) for r in grid),
              group['startup']['first_subsequent_passing_grid_ns'])
    print('PASS', root.name, nets, 'static reset drivers,', graph['tied_reset_sinks'],
          'sinks. Minimum Q/VDD',min(float(r['min_q_ratio']) for r in full))


def power(root, release):
    nl, spef = identity(root)
    modes = ('release','strong') if release else ('compatible','reprogrammed','matched','expanded')
    scenarios = {}
    instances = read(root/'connectivity.json')['components']
    names = set()
    for mode, profile in product(modes, PROFILES):
        keys = []
        for corner, side in zip(CORNERS, SIDES, strict=True):
            item = read(root/'activity'/f'{mode}-{profile}-{side}.json')
            w = item['workload']
            assert (w['mode'],w['profile'],item['corner']) == (mode,profile,corner)
            assert item['netlist'] == nl and item['spef'] == spef
            assert item['clock'] == read(HERE/'duty/reference.json')['active_SDC']
            assert item['annotated'] > 100000 and item['unannotated'] == 0
            assert w['groups'] == 128 and w['bytes'] == 512
            assert w['first'] == (19136 if mode=='strong' else 18309) and w['first']+w['active_cycles'] == w['samples']
            assert item['first_ps'] == w['first']*20000-1 and item['last_ps'] == w['samples']*20000
            assert w['releases'] == (0 if release else 256)
            assert w['addresses'] == [128,128]+([128,128] if mode == 'expanded' else [4,4])
            group = item['power_W']
            audit = item['instance_sums']
            reconcile(group, audit)
            assert audit[1]['count'] == instances
            names.add(audit[1]['names'])
            close(audit[1]['sum_W'][-1]*1000, item['total_mW'], 1e-10)
            close(item['total_mW']*.02*w['active_cycles']/w['bytes'], item['nJ_per_byte'])
            keys.append([item[k] for k in ('workload','vcd','netlist','inputs','bench','annotated')]
                        + [audit[1]['names'], audit[1]['count']])
            if side == 'typ':
                print(f"{mode:13s} {profile:7s}  {w['active_cycles']:6d} clocks  "
                      f"{item['total_mW']:.5f} mW  {item['nJ_per_byte']:.5f} nJ/byte")
        assert keys[0] == keys[1] == keys[2]
        scenarios[mode,profile] = w
    if not release:
        for p in PROFILES:
            ref = read(REFERENCE/'release/activity'/f'release-{p}-typ.json')['workload']
            comp, reprog, match, full = (scenarios[m,p] for m in modes)
            for key in ('input','boot','timing','payload','active_cycles'):
                assert ref[key] == comp[key]
            for key in ('timing','payload','active_cycles'):
                assert comp[key] == reprog[key]
            assert reprog['payload'] == match['payload']
            assert reprog['boot'] == match['boot'] == full['boot'] != comp['boot']
            assert match['timing'] == full['timing'] and full['payload'] != match['payload']
            assert match['active_cycles'] == full['active_cycles'] < reprog['active_cycles']
            strong = read(REFERENCE/'release/activity'/f'strong-{p}-typ.json')['workload']
            for key in ('timing','addresses','active_cycles','payload'):
                assert strong[key] == match[key]
            assert strong['first']-match['first'] == 827
    assert len(names) == 1
    print('PASS', root.name, len(modes)*6, 'activity-based power estimates', instances, 'instances')


def propagation(root, release):
    nl, _ = identity(root)
    raw = read(root/'original.json')
    ff = read(root/'connectivity.json')['flip_flops']
    common = read(REFERENCE.parent/'propagation/common.json')
    assert common['samples'] == 130327 and common['bits'] == 8192
    assert common['released_high_pin_differences'] == 512 and common['groups'] == 256
    label = 'release' if release else 'v10'
    if not release:
        assert common[label]['rtl'] == {p.name:digest(p) for p in (ROOT/'src').glob('*.v')}
    mapped = read(REFERENCE.parent/'propagation/mapped.json')
    assert [(r['samples'],r['injected']) for r in mapped['cases']] == [(176792,0),(176792,1)]
    bench = digest(ROOT/'verification/propagation/replay.sv')
    assert mapped['bench'] == bench
    for side in SIDES:
        folder = root/'propagation'
        t = read(folder/f'{side}-translation.json')
        assert t['side'] == side and t['netlist'] == nl and t['timescale_ps'] == 1
        sdf, = [v for k,v in raw.items() if k.startswith('sdf/nom_'+side)]
        assert t['sdf'] == sdf and t['ff_reset_arcs_excluded'] == ff
        assert t['sink_delays'] == t['validated_sdf_driver_sink_pairs'] > 80000
        assert t['ports_checked'] == 24
        for name in (('common',) if release else ('common','ports')):
            r = read(folder/f'{side}-{name}.json')
            assert r['netlist'] == t['probe'] and r['bench'] == bench
            assert r['models'] == mapped['models']
            assert r['input'] == (common[label]['vectors'] if name == 'common' else mapped['input'])
            assert [a['high_ps'] for a in r['cases']] == [9000,10000,11000]
            for row in r['cases']:
                assert row['injected'] == 0 and 0 < row['latest_ps'] <= 16000
                assert row['samples'] == (130327 if name == 'common' else 176792)
                assert row['releases'] == (92 if name == 'ports' else (0 if release else 512))
            print('PASS',root.name,name,side,'latest output change ps',
                  [a['latest_ps'] for a in r['cases']])


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions')
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--release',action='store_true')
    p.add_argument('--only',choices=['reset','power','propagation'])
    args = p.parse_args()
    folder = REFERENCE/('release' if args.release else 'selected')
    if args.only in (None, 'reset'):
        reset(folder)
    if args.only in (None, 'power'):
        power(folder,args.release)
    if args.only in (None, 'propagation'):
        propagation(folder,args.release)
