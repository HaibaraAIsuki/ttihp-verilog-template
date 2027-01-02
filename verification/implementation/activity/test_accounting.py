#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Regression for power reporting, annotation and ordered accumulation."""
from copy import deepcopy
from io import BytesIO
import json
import math
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from accounting import GROUPS, per_instance, reconcile
from waveform import check_header


class HeaderTest(unittest.TestCase):
    prefix = (b'$timescale\n  1ps\n$end\n$scope module pin_screen $end\n'
              b'$scope module chip $end\n')
    suffix = b'$scope module cell $end\n'

    def test_delayed(self):
        check_header(BytesIO(self.prefix + b'$var wire 1 ! clk $end\n' + self.suffix))
        aliases = b''.join(b'$var wire 1 x%d __delay_%d $end\n' % (i,i) for i in range(2000))
        assert len(aliases) > 32768
        check_header(BytesIO(self.prefix + aliases + b'$var wire 1 +L! clk $end\n' + self.suffix))

    def test_reject(self):
        clock = b'$var wire 1 ! clk $end\n'
        for body in (self.prefix + self.suffix + clock,
                     self.prefix + clock*2 + self.suffix,
                     self.prefix + clock.replace(b' 1 ', b' 2 ') + self.suffix,
                     self.prefix.replace(b'1ps', b'1ns') + clock + self.suffix,
                     self.prefix.replace(b'chip', b'wrong') + clock + self.suffix):
            with self.assertRaises(AssertionError):
                check_header(BytesIO(body))


class AccountingTest(unittest.TestCase):
    def setUp(self):
        folder = HERE.parents[2]/'evidence/v10/physical/release/activity'
        self.item = json.loads((folder/'strong-reserve-typ.json').read_text())
        self.groups = self.item['power_W']
        self.audit = self.item['instance_sums']

    def test_discrepancy(self):
        reconcile(self.groups,self.audit)
        total = self.groups['Total'][1][3]
        groups = math.fsum(v[1][3] for k,v in self.groups.items() if k!='Total')
        self.assertGreater(abs(groups-total), 1e-7)
        self.assertAlmostEqual(total-groups, 1.0038e-7, places=14)
        self.assertEqual(self.audit[1]['count'],86888)
        self.assertAlmostEqual(self.item['total_mW'],self.audit[1]['sum_W'][3]*1000)
        self.assertLess(abs(self.audit[1]['sum_W'][3]-groups),4.1e-9)

    def test_reject_aggregate_corruption(self):
        for name in self.groups:
            for i in range(2):
                for j in range(3):
                    bad = deepcopy(self.groups)
                    # Change a component and the corresponding total together.
                    bad[name][i][j]+=1.e-6
                    bad[name][i][3]+=1.e-6
                    with self.assertRaises(AssertionError):
                        reconcile(bad,self.audit)

    def test_wrong_source(self):
        self.audit[1]['names']='0'*64
        with self.assertRaises(AssertionError):
            reconcile(self.groups,self.audit)

    def test_nonfinite(self):
        self.groups['Clock'][1][0]=float('nan')
        with self.assertRaises(AssertionError):
            reconcile(self.groups,self.audit)

    def test_duplicate_instance(self):
        with self.assertRaises(AssertionError):
            per_instance('INSTANCES 30001\nPower (Watts)\n---\n0 0 0 0 U1\n0 0 0 0 U1\nENDINSTANCES\n')


class OrderedAccumulationTest(unittest.TestCase):
    # Independent C float sums of the three components, followed by their
    # sum. The large row is printed first in both power-sorted tables, but
    # switches places with the last cell in instance-name order.
    summaries = ('1.30035158e-03 1.29961365e-04 4.00133240e-06 1.43431430e-03',
                 '1.30001712e-03 1.30009852e-04 4.00082263e-06 1.43402780e-03')

    @classmethod
    def setUpClass(cls):
        big = '1.000000047e-03 9.999999747e-05 9.999999975e-07 1.101000002e-03'
        small = '9.999999939e-09 9.999999717e-10 1.000000013e-10 1.110000003e-08'
        sections = []
        for first, summary in zip((0, 30000), cls.summaries, strict=True):
            cells = ''.join(f'{small} U{k:05d}\n' for k in range(30001) if k != first)
            sections.append(f'Total   {summary} 100.0%\nINSTANCES 30001\nPower (Watts)\n'
                            f'---\n{big} U{first:05d}\n{cells}ENDINSTANCES\n')
        cls.body = ''.join(sections)
        cls.audit = per_instance(cls.body)
        cls.groups = {k: [[0.]*4 for _ in range(2)] for k in GROUPS}
        cls.groups['Sequential'] = [r['sum_W'][:] for r in cls.audit]
        cls.groups['Total'] = [list(map(float, row.split())) for row in cls.summaries]

    def test_replay_and_energy_are_separate(self):
        reconcile(self.groups, self.audit)
        a, b = self.audit
        self.assertEqual(a['sum_W'], b['sum_W'])
        self.assertNotEqual(a['binary32_W'], b['binary32_W'])
        self.assertNotEqual(a['table'], b['table'])
        self.assertGreater(abs(a['sum_W'][3] - self.groups['Total'][0][3]), 3.e-7)

    def test_wrong_order(self):
        with self.assertRaises(AssertionError):
            per_instance(self.body.replace(self.summaries[0], self.summaries[1]))

    def test_one_printed_digit(self):
        with self.assertRaises(AssertionError):
            per_instance(self.body.replace('1.43431430e-03', '1.43431431e-03'))

    def test_wrong_scale(self):
        groups, audit = deepcopy((self.groups, self.audit))
        replay = [x*2 for x in audit[0]['binary32_W']]
        groups['Total'][0] = [float(f'{x:.8e}') for x in replay]
        audit[0]['binary32_W'] = replay
        with self.assertRaises(AssertionError):
            reconcile(groups, audit)

    def test_corruption(self):
        for name in ('Total', 'Sequential'):
            groups = deepcopy(self.groups)
            groups[name][0][0] += 1.e-6
            groups[name][0][3] += 1.e-6
            with self.assertRaises(AssertionError):
                reconcile(groups, self.audit)
        for change in ('missing', 'swapped'):
            audit = deepcopy(self.audit)
            if change == 'missing':
                del audit[0]['binary32_W']
            else:
                audit[0]['binary32_W'] = audit[1]['binary32_W']
            with self.assertRaises(AssertionError):
                reconcile(self.groups, audit)


if __name__=='__main__':
    if not __debug__:
        sys.exit('Enable assertions.')
    unittest.main()
