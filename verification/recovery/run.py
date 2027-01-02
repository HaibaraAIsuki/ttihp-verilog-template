#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Prove SPI release and recovery from arbitrary pin histories, then check witnesses."""
import argparse
import json
from pathlib import Path
import re
import runpy
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
REPLAY = runpy.run_path(str(HERE/'replay.py'))
BASE = REPLAY['BASE']
ROOT, make, digest = (BASE[k] for k in ('ROOT', 'make', 'digest'))
E = ROOT/'evidence/v10'
ARCHIVE = E/'recovery/summary.json'
NAMES = ('three_cs', 'thirteen_idle', 'hold_high')


def read(path):
    return json.loads(path.read_bytes())


def calculate(path, name, setup):
    work = path/('run_'+name)
    log = (work/'logfile.txt').read_text()
    assert (work/'status').read_text().split()[0] == 'PASS'
    assert 'DONE (PASS, rc=0)' in log and 'ERROR:' not in log and 'FAILED' not in log
    for item, expected in setup['fixture'].items():
        if item not in ('run.sby', 'routes.hex'):
            assert digest(work/'src'/item) == expected
    smt = work/'model/design_smt2.smt2'
    text = smt.read_text()
    assert not re.search(r'^; yosys-smt2-assume ', text, re.M)
    assert re.findall(r'^; yosys-smt2-anyseq \S+ (\d+) \S+ (\w+)$', text, re.M) == [('12','pins')]
    stat = dict(status='PASS', model=digest(smt), log=digest(work/'logfile.txt'))
    if name == 'safety':
        assert 'successful proof by k-induction.' in log and 'Temporal induction successful.' in log
        assert 'returned pass for basecase' in log and 'returned pass for induction' in log
        assert re.findall(r'Checking assertions in step (\d+)\.', log) == list('012345')
        assert len(re.findall(r'^; yosys-smt2-assert ', text, re.M)) == 12
        # Verify that the unconstrained bytes are present in the compiled model.
        fresh = [json.loads(x) for x in re.findall(r'^; yosys-smt2-witness (.*)$', text, re.M)]
        cells = set()
        for i in range(4):
            for reg, width, start in [('x',8,0), ('tx',8,0), ('drive_value',1,3)]:
                key = [f'\\engine[{i}].genblk1.p', '\\'+reg]
                row, = [r for r in fresh if r['path']==key and r['type']=='init']
                assert row['width']==width and row['offset']==start
                cells.add(row['smtname'])
        assert len(cells) == 12
        return dict(stat, depth=6, assertions=12, method='k-induction', free_initial=12)
    assert len(re.findall(r'^; yosys-smt2-cover ', text, re.M)) == len(NAMES)
    entry = re.findall(r'Reached cover statement in step (\d+) at quad: quad.sv:(\d+)\.', log)
    assert len(entry) == len(NAMES)
    decoded = {}
    for k, (step, line) in enumerate(entry):
        yw = work/'engine_0'/f'trace{k}.yw'
        v = REPLAY['decode'](yw)
        assert v['steps'] == int(step)+1
        point, trace = REPLAY['replay'](path, v)
        lines = (path/'quad.sv').read_text().splitlines()
        covers = [i for i, s in enumerate(lines,1) if s.strip().startswith('cover(')]
        assert covers[NAMES.index(point)] == int(line)
        decoded[point] = dict(vector=v, trace=trace, yw=digest(yw), replay=digest(path/f'{point}.log'))
    assert set(decoded) == set(NAMES)
    return dict(stat, depth=120, witnesses=decoded)


def validate(record, replay):
    with tempfile.TemporaryDirectory() as directory:
        folder = Path(directory)/'test'
        assert record['setup'] == make(folder)
        same = [r['name'] for r in read(E/'commands/summary.json')['cases']
                if r['contract'] == record['setup']['contract']]
        assert set(same) == {'peak','reserve'}
        for file, h in record['source'].items():
            assert digest(ROOT/file) == h
        for key in ('safety','reach'):
            rule = record[key]
            assert rule['status'] == 'PASS'
            for h in ('model','log'):
                assert re.fullmatch('[0-9a-f]{64}', rule[h])
        pf = record['safety']
        assert pf['method']=='k-induction' and pf['depth']==6
        assert pf['assertions']==pf['free_initial']==12
        obs = record['reach']
        assert obs['depth']==120 and set(obs['witnesses'])==set(NAMES)
        for name, data in obs['witnesses'].items():
            v, trace = data['vector'], data['trace']
            assert 2 <= v['steps'] <= obs['depth']
            assert REPLAY['check'](v, trace)==name
            if replay:
                assert REPLAY['replay'](folder, v)==(name, trace)
            print('PASS', name, 'witness at half-step', v['steps']-1, 'plus 16 idle samples')
    print('PASS unbounded k-induction record, 12 assertions, no peer timing assumptions')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('path', type=Path, nargs='?', help='run directory, omit to review the archive')
    p.add_argument('--review', action='store_true', help='reassemble the record using an existing run')
    p.add_argument('--replay', action='store_true', help='repeat the Icarus runs when checking records')
    args = p.parse_args()
    if not args.path:
        assert not args.review
        validate(read(ARCHIVE), args.replay)
        return
    path = args.path.resolve()
    if not args.review:
        make(path)
        for key in ('safety','reach'):
            subprocess.run(['sby','-f','run.sby',key], cwd=path, check=True)
    setup = read(path/'setup.json')
    src = {str((HERE/file).relative_to(ROOT)):digest(HERE/file) for file in ('run.py','replay.py')}
    result = dict(source=setup['source'] | src, setup=setup)
    for key in ('safety','reach'):
        result[key] = calculate(path, key, setup)
    result['versions'] = {}
    for cmd in (['yosys','-V'], ['sby','--version'], ['boolector','--version'], ['iverilog','-V']):
        result['versions'][cmd[0]] = subprocess.check_output(cmd, text=True).splitlines()[0]
    validate(result, args.replay)
    (path/'summary.json').write_text(json.dumps(result, indent=2)+'\n')


if __name__ == '__main__':
    if not __debug__:
        sys.exit('Enable assertions.')
    main()
