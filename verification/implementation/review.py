#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Cross-check compact records. Run layout.py separately to compare actual views."""
import argparse
import csv
import hashlib
from itertools import product
import json
import math
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
from layout import CORNERS, REFERENCE


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def table(path, count):
    with path.open(newline="") as file:
        rows = list(csv.DictReader(file))
    assert len(rows) == count, (path, len(rows))
    assert all(None not in r and None not in r.values() for r in rows)
    return rows


def index(rows, *keys):
    result = {tuple(r[k] for k in keys): r for r in rows}
    assert len(result) == len(rows)
    return result


def close(x, y, atol=0.000002):
    assert math.isclose(float(x), float(y), abs_tol=atol), (x, y)


def geometry(folder, layout, ff):
    views, metrics = layout['views'], layout['metrics']
    assert len(views) == 10 and len(set(layout['zero'])) == len(layout['zero']) == 66
    assert metrics['design__instance__count__macros'] == 6
    density = read(folder/'density.json')
    gds = read(folder/'gds/geometry.json')
    graph = read(folder/'connectivity.json')
    wires = read(folder/'routing/wires.json')
    pre = read(folder/'precheck.json')
    assert (views['def'] == gds['def_digest'] == graph['def_sha256'] ==
            wires['source'] == density['def_sha256'])
    assert density['cells_sha256'] == digest(HERE/'cells.csv')
    assert gds['comparison'] and gds['macros'] == graph['rams'] == 6
    assert gds['signal_pins'] == graph['inputs'] + graph['outputs'] == 43
    assert gds['user_pins'] == graph['outputs'] == 24
    assert graph['functional_max_fanout'] <= 8 and graph['flip_flops'] == ff
    assert graph['clock_sinks'] == dict(falling=24, rising=ff-24+6)
    assert graph['tied_reset_sinks'] == ff-2 and graph['asynchronous_reset_sinks'] == 2
    assert sum(int(k)*n for k, n in graph['reset_ties_by_loads'].items()) == ff-2
    geom = density['geometry']
    assert geom['filled'] and geom['changes'] == 0
    assert geom['components'] == graph['components'] == gds['components'] == metrics['design__instance__count']
    close(geom['active_nm2']/1e6, gds['active_um2'])
    close(gds['active_um2'], metrics['design__instance__area__stdcell'], 0.501)
    close(100*geom['active_nm2']/geom['legal_nm2'], density['mean_pct'])
    assert density['mean_pct'] < 60
    for category in ('regular', 'narrow'):
        peak = density[category]
        assert peak['verdict'] == 'PASS' and peak['exact']
        close(peak['lower_pct'], peak['upper_pct'])
        close(100*float(peak['used_nm2'])/float(peak['legal_nm2']), peak['upper_pct'])
    windows = table(folder/'gds/windows.csv', gds['anchors'])
    assert len(windows) == 1716 and len(gds['metals']) == 4
    for key, metal in gds['metals'].items():
        close(max(float(r[key]) for r in windows), metal['peak_pct'])
    assert not wires['without_route'] and wires['nets'] == graph['signal_nets'] == metrics['route__net']
    assert wires['vias'] == metrics['route__vias'] == sum(wires['via_types'].values())
    close(wires['length_um'], metrics['route__wirelength'], 1)
    close(wires['length_um'], sum(wires['by_layer_um'].values()))
    close(wires['length_um'], sum(wires['by_type_um'].values()))
    assert pre['local_pass'] and pre['exit_code'] == 0 and len(pre['checks']) == 10
    assert len(pre['markers']) == 3 and set(pre['markers'].values()) == {0}
    assert not pre['failures'] and not pre['unexpected_or_missing']
    reference = read(HERE/'duty/reference.json')
    assert pre['pdk'] == reference['PDK'] and pre['digest'] == reference['container']
    top = 'tt_um_haibara_ppe1_cplus'
    for ext, key in [('v','nl'), ('lef','lef')]:
        assert pre['inputs'][top+'.'+ext] == views[key]
    assert pre['inputs'][top+'.gds'] == gds['gds_digest']
    return gds['active_um2'], density['mean_pct'], density['regular']['upper_pct']


def timing(folder, layout, ff):
    report = folder/'duty'
    refs = read(report/'sources.json')
    assert refs['reference'] == read(HERE/'duty/reference.json')
    assert refs['tcl_digest'] == digest(HERE/'duty/checks.tcl')
    assert layout['views']['nl'] in refs['sha256'].values()
    metrics = layout['metrics']
    keys = ('high_pct', 'corner')
    views = index(table(report/'views.csv', 33), *keys)
    audit = index(table(report/'audit.csv', 33), *keys)
    groups = index(table(report/'groups.csv', 528), *keys, 'check', 'group')
    outputs = index(table(report/'outputs.csv', 1584), *keys, 'check', 'end')
    pins = [f'{bus}[{i}]' for bus in ('uo_out','uio_out','uio_oe') for i in range(8)]
    worst = read(report/'worst.json')
    assert worst['views'] == 33 and worst['samples_pass_targets']
    assert worst['low_pulse_SRAM_checks'] == worst['independent_min_period_checks'] == 0
    assert set(views) == set(audit) == set(product(map(str, range(45,56)), CORNERS))
    terms = ('setup_ns', 'hold_ns', 'pulse_ns', 'max_slew_slack',
             'max_fanout_slack', 'max_capacitance_slack')
    for key, row in views.items():
        duty, corner = key
        assert all(float(row[k]) >= 0 for k in terms)
        assert int(row['high_pulse_count']) == ff+6 and int(row['low_pulse_count']) == ff
        assert int(row['sram_high_pulse_count']) == 6 and int(row['pulse_negative']) == 0
        cert = audit[key]
        assert int(cert['sinks']) == ff+6 and int(cert['inverted_sinks']) == 24
        assert int(cert['dummy_drivers_without_load']) == metrics['timing__unannotated_net__count']
        assert int(cert['path_outliers']) == int(cert['pulse_outliers']) == 0
        assert int(cert['pulses_tested']) == 2*ff+6
        for check, reset, floor in [('setup','recovery',2.0), ('hold','removal',0.08)]:
            for suffix in ('negative', 'below_target'):
                assert int(row[check+'_'+suffix]) == 0
            value = row[check+'_ns']
            assert float(value) >= floor
            if duty == '50':
                close(value, metrics['timing__'+check+'__ws__corner:'+corner])
            group = {g: groups[key+(check, g)] for g in ('all',reset,'sram_'+check,
                     'outputs_'+check,'rr','rf','fr','ff')}
            assert int(group[reset]['endpoints']) == 2
            assert int(group['sram_'+check]['endpoints']) == 261
            assert int(group['outputs_'+check]['endpoints']) == 24
            assert group['all']['endpoints'] == row[check+'_endpoints']
            close(group['all']['slack_ns'], value)
            close(min(float(r['slack_ns']) for r in group.values() if int(r['endpoints'])), value)
            close(min(float(outputs[key+(check,p)]['slack_ns']) for p in pins),
                  group['outputs_'+check]['slack_ns'])
    for k in terms[:3]:
        close(min(float(r[k]) for r in views.values()), worst[k])
    cross = index(table(folder/'cross-rc/cross.csv', 30), 'R_change_pct', 'C_change_pct', *keys)
    stress = read(folder/'cross-rc/worst.json')
    assert stress['all_nonnegative'] and stress['samples'] == 30 and stress['additional_views'] == 24
    for duty, corner in product(('45','55'), CORNERS):
        for term in terms:
            close(cross['0','0',duty,corner][term], views[duty,corner][term])
        for r, c in product(('-5','5'), repeat=2):
            assert all(float(cross[r,c,duty,corner][k]) >= 0 for k in terms)
    for term in terms:
        close(min(float(r[term]) for r in cross.values()), stress['worst'][term][term])
    samples = index(table(folder/'sensitivity/sensitivity.csv', 8), 'add_R_pct','add_C_pct', *keys)
    for duty in ('45','55'):
        for delta in ('0','1','2','5'):
            val = samples[delta,delta,duty,CORNERS[-1]]['setup_ns']
            if delta in ('0','5'):
                close(val, cross[delta,delta,duty,CORNERS[-1]]['setup_ns'])
    return worst['setup_ns'], worst['hold_ns'], stress['worst']['setup_ns']['setup_ns']


def ports(folder, layout, ff):
    root = folder/'ports'
    report = read(root/'summary.json')
    assert report['definition'] == layout['views']['def']
    assert report['queries'] == digest(HERE/'ports.tcl')
    assert report['pairs'] == 17 and report['clocks'] == ff+6
    assert report['setup_ports'] == report['hold_ports'] == 378 and report['sync_checks'] == 306
    rows = table(root/'ports.csv', 756)
    links = table(root/'links.csv', 306)
    clocks = index(table(root/'clock.csv', 9), 'high_pct', 'corner')
    for duty, corner in product(('45','50','55'), CORNERS):
        assert int(clocks[duty,corner]['sinks']) == ff+6
    close(max(float(r['max_slew_ns']) for r in clocks.values()), report['max_clock_slew_ns'])
    for check, name in [('min','hold'), ('max','setup')]:
        for kind in ('input','output','sync'):
            relevant = links if kind == 'sync' else [r for r in rows if r['direction'] == kind]
            by_pin = index([r for r in relevant if r['check'] == check], 'high_pct','corner','signal')
            assert {k[:2] for k in by_pin} == set(clocks)
            signals = {k[2] for k in by_pin}
            assert len(signals) == dict(sync=17,input=18,output=24)[kind]
            assert len(by_pin) == 9*len(signals)
            value = min(float(r['slack_ns']) for r in by_pin.values())
            assert value >= 0
            close(report[kind+'_'+name]['slack_ns'], value)


def review(folder, release):
    ff = 3056 if release else 3088
    layout = read(folder/'layout.json')
    if not release:
        src = read(folder/'frozen.json')
        for name, expected in src['source'].items():
            assert digest(ROOT/name) == expected, name
        assert src['merge']['RT_MAX_LAYER'] == 'Metal4'
        assert read(folder/'precheck.json')['inputs']['info.yaml'] == digest(ROOT/'info.yaml')
    area, mean, peak = geometry(folder, layout, ff)
    setup, hold, stress = timing(folder, layout, ff)
    ports(folder, layout, ff)
    print('PASS', folder.name, 'FF', ff, 'active um2', area, 'mean %', round(mean,3),
          'regular peak %', round(peak,3), 'swept min setup/hold ns', setup, hold,
          'stress min setup ns', stress)


if __name__ == '__main__':
    if not __debug__:
        sys.exit('Enable assertions')
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--release', action='store_true')
    p.add_argument('--data', type=Path, help='directory with compact records')
    a = p.parse_args()
    review(a.data or REFERENCE/('release' if a.release else 'selected'), a.release)
