# SPDX-License-Identifier: Apache-2.0
"""Reconcile two OpenSTA summaries with an independent sum of every instance."""
import hashlib
import math
import re
import struct

GROUPS = ('Sequential', 'Combinational', 'Clock', 'Macro', 'Pad', 'Total')
# Explicit numerical audit thresholds for reported accumulations. These are
# not timing, electrical or energy specifications. Use a tighter bound on the
# arithmetic within a single printed row.
ROW_REL = 2**-22
AGG_REL = 2**-16
LEAK_REL = 2**-10
_FLOAT = struct.Struct('>f')


def row_ok(row):
    assert len(row) == 4 and all(map(math.isfinite, row))
    scale = math.fsum(abs(x) for x in row[:3])
    # Some diode internal contributions are negative. Keep their sign.
    assert abs(math.fsum(row[:3])-row[3]) <= ROW_REL * scale, row


def binary32(value):
    return _FLOAT.unpack(_FLOAT.pack(value))[0]


def accumulate(values):
    # Reproduce one binary32 rounding at each input and each addition.
    total = 0.0
    for value in values:
        total = binary32(total + binary32(value))
    return total


def printed(row):
    # The summary uses report_power -digits 8 (nine significant digits).
    return [float(format(x, '.8e')) for x in row]


def agrees(row, reference):
    limits = (AGG_REL, AGG_REL, LEAK_REL, AGG_REL)
    return all(abs(a-b) <= limit*b for a, b, limit in zip(row, reference, limits, strict=True))


def per_instance(body):
    totals = re.findall(r'^Total\s+(\S+)\s+(\S+)\s+(\S+)\s+(\S+)\s+', body, re.M)
    records = []
    for count, table in re.findall(r'^INSTANCES (\d+)\n(.*?)^ENDINSTANCES$', body, re.M | re.S):
        headers, _, data = table.partition('---\n')
        assert 'Power (Watts)' in headers and data
        rows = {}
        for line in data.splitlines():
            a, b, c, total, name = line.split()
            assert name not in rows
            row = tuple(map(float, (a, b, c, total)))
            row_ok(row)
            rows[name] = row
        assert len(rows) == int(count) and int(count) > 30000
        record = dict(
            count=int(count),
            names=hashlib.sha256(('\n'.join(sorted(rows))+'\n').encode()).hexdigest(),
            table=hashlib.sha256(data.encode()).hexdigest(),
            sum_W=[math.fsum(x) for x in zip(*rows.values(), strict=True)])
        # On these flat designs the pinned STA accumulates the three columns
        # in instance-name order. The instance report itself is power-sorted.
        # Its ten significant digits recover each underlying binary32 value.
        names = {name.replace('\\', ''): name for name in rows}
        assert len(names) == len(rows)
        order = [names[key] for key in sorted(names)]
        replay = [accumulate(rows[name][j] for name in order) for j in range(3)]
        replay.append(accumulate(replay))
        assert len(totals) == 2 and len(records) < 2
        report = list(map(float, totals[len(records)]))
        assert printed(replay) == report, (len(records), 'Total', report, replay)
        # Keep earlier in-tolerance records byte-compatible for grid replays.
        # Archive the independent reconstruction for out-of-band summaries.
        if not agrees(report, record['sum_W']):
            for j in range(3):
                assert math.fsum(abs(row[j]) for row in rows.values()) <= 2*record['sum_W'][j]
            record['binary32_W'] = replay
        records.append(record)
    assert len(records) == len(totals) == 2
    return records


def reconcile(groups, audit):
    assert set(groups) == set(GROUPS) and all(len(items) == 2 for items in groups.values())
    assert len(audit) == 2 and audit[0]['names'] == audit[1]['names']
    assert audit[0]['count'] == audit[1]['count'] and audit[0]['count'] > 30000
    for i, record in enumerate(audit):
        for field in ('names', 'table'):
            assert re.fullmatch('[0-9a-f]{64}', record[field])
        for values in groups.values():
            row_ok(values[i])
        ref = record['sum_W']
        row_ok(ref)
        assert all(value > 0 for value in ref)
        by_group = [math.fsum(groups[k][i][j] for k in GROUPS[:-1]) for j in range(4)]
        assert agrees(by_group, ref), (i, 'groups', by_group, ref)
        report = groups['Total'][i]
        if 'binary32_W' in record:
            replay = record['binary32_W']
            row_ok(replay)
            assert all(binary32(x) == x for x in replay)
            assert accumulate(replay[:3]) == replay[3]
            assert printed(replay) == report and not agrees(report, ref), (i, report, replay)
            # Also reject impossible archived magnitudes. The accumulated
            # input and addition errors are bounded by gamma_n times the
            # absolute sum, checked above to be at most twice each sum.
            nu = (record['count'] + 1) * 2**-24
            assert 0 < nu < 1
            for j in range(3):
                assert abs(replay[j]-ref[j]) <= 2*nu/(1-nu)*ref[j]
        else:
            assert agrees(report, ref), (i, 'Total', report, ref)
