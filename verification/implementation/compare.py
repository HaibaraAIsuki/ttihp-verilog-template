#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Compute like-for-like physical and energy differences from the archived results."""
import argparse
import csv
from itertools import product
import json
import math
from pathlib import Path
import sys

DATA = Path(__file__).resolve().parents[2]/'evidence/v10/physical'
REF = DATA/'release'
NEW = DATA/'selected'
SIDES = ('typ', 'slow', 'fast')


def read(folder, name):
    return json.loads((folder/(name+'.json')).read_bytes())


def physical(folder):
    layout = read(folder, 'layout')
    density = read(folder, 'density')
    duty = read(folder, 'duty/worst')
    stress = read(folder, 'cross-rc/worst')
    routing = read(folder, 'routing/wires')
    graph = read(folder, 'connectivity')
    assert len(layout['zero']) == 66 and stress['all_nonnegative']
    assert duty['samples_pass_targets'] and duty['views'] == 33
    return {
        'flip_flops': graph['flip_flops'],
        'signal_nets': graph['signal_nets'],
        'clock_cells': graph['clock_buffer_or_inverter_count'],
        'delay_cells': graph['delay_cells'],
        'protection_diodes': graph['protection_diodes'],
        'longest_wire_um': routing['route__wirelength__max'],
        'active_um2': density['geometry']['active_nm2']/1e6,
        'mean_density_pct': density['mean_pct'],
        'peak_density_pct': density['regular']['upper_pct'],
        'peak_narrow_pct': density['narrow']['upper_pct'],
        'routed_um': routing['length_um'],
        'vias': routing['vias'],
        'setup_ns': layout['metrics']['timing__setup__ws'],
        'hold_ns': layout['metrics']['timing__hold__ws'],
        'duty_setup_ns': duty['setup_ns'],
        'duty_hold_ns': duty['hold_ns'],
        'pulse_ns': duty['pulse_ns'],
        'rc_setup_ns': stress['worst']['setup_ns']['setup_ns'],
        'rc_hold_ns': stress['worst']['hold_ns']['hold_ns'],
        'rc_slew_ns': stress['worst']['max_slew_slack']['max_slew_slack'],
        'rc_cap_pF': stress['worst']['max_capacitance_slack']['max_capacitance_slack'],
    }


def window(folder, mode, profile, side, wait, timed):
    tag = mode+'-'+profile
    key = ('wait-' if wait else '')+tag
    if timed:
        assert side == 'typ'
        sub = 'timed/'+key
    elif wait:
        sub = 'idle/'+tag+'-8'
    else:
        sub = 'activity/'+tag
    row = read(folder, sub+'-'+side)
    w = row['workload']
    power = row['total_mW']
    assert (w['mode'], w['profile'], w['bytes']) == (mode, profile, 512)
    assert row['unannotated'] == 0 and math.isclose(row['instance_sums'][1]['sum_W'][3]*1000, power)
    assert math.isclose(row['nJ_per_byte'], power*.02*w['active_cycles']/512)
    out = {'power_mW': power, 'energy_nJ_per_byte': row['nJ_per_byte'],
           'clock_mW': 1000*row['power_W']['Clock'][1][3]}
    if not timed:
        grid = read(folder, 'grid/'+key+'-'+side)
        assert grid['raw']['load_factor'] == 1 and abs(grid['raw']['total_W']*1000-power) < .001
        out['grid_max_mV'] = 1000*grid['worst_loss_V']
        out['grid_p99_mV'] = 1000*grid['p99_loss_V']
    return w, out


def differences(section, a, b):
    assert a.keys() == b.keys()
    for k, old in a.items():
        new = b[k]
        assert old > 0 and new > 0 and math.isfinite(old+new)
        yield [*section, k, f'{old:.9f}', f'{new:.9f}', f'{new-old:+.9f}', f'{100*(new/old-1):+.6f}']


def rows():
    yield ['comparison', 'corner', 'profile', 'cpu', 'delay', 'metric', 'first', 'second',
           'difference', 'relative_pct']
    yield from differences(('2+2_to_V10', '', '', '', ''), physical(REF), physical(NEW))
    # The old delay intervals can straddle zero. A relative change
    # would have no useful interpretation across a sign change.
    def gaps(folder):
        rec = read(folder, 'turnoff/turnoff')['worst']
        return [rec['nominal_fs'], rec['minimum']['gap_min_fs'], min(rec['cross_view_fs'])]
    for rule, x, y in zip(('nominal','with_rc','cross_view'), gaps(REF), gaps(NEW), strict=True):
        assert y > 0
        yield ['2+2_to_V10', '', 'high_release', '', rule, 'min_data_after_oe_ns',
               f'{x/1e6:.9f}', f'{y/1e6:.9f}', f'{(y-x)/1e6:+.9f}', '']
    for left, right in [('release','compatible'), ('strong','matched')]:
        for side in SIDES:
            a = read(REF, f'launch/{left}-{side}')
            b = read(NEW, f'launch/{right}-{side}')
            if left == 'release':
                assert a['workload']['vectors'] == b['workload']['vectors']
            assert a['corner'] == b['corner']
            def startup(row):
                n = row['workload']['active_cycles']
                assert math.isclose(row['launch_nJ'], row['total_mW']*.02*n)
                return {'cycles': n, 'launch_uJ': row['launch_nJ']/1000}
            yield from differences((left+'_to_'+right, side, 'launch', 'loader', 'zero'), startup(a), startup(b))
    pairs = [(REF, 'release', NEW, 'compatible'), (REF, 'strong', NEW, 'matched'),
             (NEW, 'matched', NEW, 'expanded')]
    for src, left, dest, right in pairs:
        for side, profile, wait, timed in product(SIDES, ('peak','reserve'), (False,True), (False,True)):
            if (timed and side != 'typ') or ((timed or wait) and left == 'release'):
                continue
            args = profile, side, wait, timed
            u, a = window(src, left, *args)
            v, b = window(dest, right, *args)
            for k in ('timing','active_cycles','bytes','groups','profile'):
                assert u[k] == v[k]
            assert (u['payload'] == v['payload']) == (right != 'expanded')
            assert (u['addresses'] == v['addresses']) == (right != 'expanded')
            if left == 'release':
                assert u['input'] == v['input'] and u['boot'] == v['boot']
            header = (left+'_to_'+right, side, profile, 'wait' if wait else 'scratch',
                      'inertial' if timed else 'zero')
            yield from differences(header, a, b)


    # Quantify the controller change independently of the layout and the
    # effect of propagation delay independently of the program.
    for folder, mode in ((REF,'strong'), (NEW,'matched'), (NEW,'expanded')):
        for side, profile, timed in product(SIDES, ('peak','reserve'), (False,True)):
            if timed and side != 'typ':
                continue
            u, a = window(folder, mode, profile, side, False, timed)
            v, b = window(folder, mode, profile, side, True, timed)
            assert v['base_trace'] == u['vectors'] and v['base_boot'] == u['boot']
            assert v['shift_count'] == 8 and u['payload'] == v['payload']
            assert u['active_cycles'] == v['active_cycles']
            label = (mode, side, profile, 'scratch_to_wait', 'inertial' if timed else 'zero')
            yield from differences(label, a, b)
        for profile, wait in product(('peak','reserve'), (False,True)):
            u, a = window(folder, mode, profile, 'typ', wait, False)
            v, b = window(folder, mode, profile, 'typ', wait, True)
            assert u == v
            label = (mode, 'typ', profile, 'wait' if wait else 'scratch', 'zero_to_inertial')
            yield from differences(label, {k:a[k] for k in b}, b)


if __name__ == '__main__':
    if not __debug__:
        sys.exit('Enable assertions.')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', type=Path, help='verify an existing comparison CSV')
    args = parser.parse_args()
    records = list(rows())
    if args.check:
        with args.check.open(newline='') as f:
            assert list(csv.reader(f)) == records
        print('PASS', len(records)-1, 'physical and workload comparisons')
    else:
        csv.writer(sys.stdout, lineterminator='\n').writerows(records)
