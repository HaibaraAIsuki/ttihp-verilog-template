#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Cross-check both 16-bit instruction spaces and prove fault writeback safety."""
import argparse
from collections import Counter
from hashlib import sha256
import itertools
import json
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
RECORD = ROOT / 'evidence/v10/encoding-ppe/summary.json'
RTL = ('ppe_engine.v', 'ppe_sample_filter.v')
FORMAL = (*RTL, 'forward_properties.vh')
FILES = ('check.py', 'check.sby', 'forward_properties.vh', 'exhaust.sv', 'seal.sv')
SDK = ROOT / 'sdk/assembler.py'
COVERS = {'reserved_a1', 'reserved_tx', 'bad_lookup', 'invalid_return',
          'invalid_seal', 'malformed_command', 'pop_overlap', 'push_overlap'}
EXPECTED = {'v9': 20793, 'b601': 20284}
SEAL = 'PASS SEAL running faulted parked idle restart'


def inputs():
    paths = [SDK, *(HERE / name for name in FILES),
             *(ROOT / 'src' / name for name in (*RTL, 'owned.v', 'tt_um_haibara_ppe1_cplus.v'))]
    return {str(p.relative_to(ROOT)): sha256(p.read_bytes()).hexdigest() for p in paths}


def words(isa):
    """Enumerate every operand combination using the SDK and check its bit positions."""
    sdk = runpy.run_path(str(SDK))
    encode = sdk['ENCODERS'][isa]
    size = 128 if isa == 'b601' else 256
    legal = {}

    def add(name, code, *args):
        actual = encode(name, list(map(str, args)), {}, size)
        assert actual == code and code not in legal, (isa, name, args, code, actual)
        legal[code] = name

    for name, code in [
            ('END', 0), ('RET', 0xc000), ('FAIL', 0xe000), ('CHECKPOINT', 0xe001),
            ('TXRELOAD', 0xa100), ('TXFROMRX', 0xa101), ('STX', 0xa102), ('STY', 0xa103),
            ('TX', 0xa104), ('TY', 0xa105), ('MATCH', 0xa106), ('SNAP', 0xa107),
            ('PUBLISH', 0xa108), ('CMPX', 0xa109)]:
        add(name, code)
    for lane in range(4):
        add('SNAP', 0xa110 + lane, lane)
        add('FRESH', 0xa114 + lane, lane)
        for order, key in enumerate(('LSB', 'MSB')):
            bits = (order << 2) | lane
            add('SAMPLE', 0x4000 | bits, lane, key)
            add('TXBIT', 0x5000 | bits, lane, key)
            if lane < 3:
                for level in range(2):
                    add('TXSIDE', 0x5008 | (level << 4) | bits, lane, key, level)
        for level in range(2):
            add('EXPECT', 0x8000 | (level << 2) | lane, lane, level)
            selection = (lane << 10) | (level << 9)
            for t in range(size):
                add('BRPIN', 0xd000 | selection | t, lane, level, t)
                if isa == 'b601':
                    add('GUARD', 0xd100 | selection | t, lane, level, t)
            for n in range(512):
                add('WAIT', 0x3000 | selection | n, lane, level, n + 1)
    for m, b, e in itertools.product(range(16), repeat=3):
        add('DRIVE', 0x2000 | (m << 8) | (b << 4) | e, m, b, e)
    for n in range(4096):
        add('DELAY', 0x1000 | n, n + 1)
    for n in range(1, 256):
        add('COUNT', 0x6000 | n, n)
    for name, code in [('LOOP', 0x7000), ('JUMP', 0x9000), ('BEQ', 0x9100), ('CALL', 0xb000)]:
        for t in range(size):
            add(name, code | t, t)
    for name, code in [('TXIMM', 0xa000), ('CMP', 0xa200), ('LDX', 0xa300), ('LDY', 0xa400)]:
        for b in range(256):
            add(name, code | b, b)
    for name, code in [('TXGET', 0xf000), ('RXPUT', 0xf800)]:
        for n in range(2048):
            add(name, code | n, n + 1 if n < 2047 else 'FOREVER')
    if isa == 'b601':
        add('DISARM', 0xa10a)
        add('LOOKUP', 0xa580, 0)
        add('LOOKUP', 0xa5c0, 1)
    assert len(legal) == EXPECTED[isa]

    # Include only words that should avoid a fault with the prepared operands.
    mask = b''.join(b'1\n' if i in legal and i != 0xe000 else b'0\n' for i in range(65536))
    stats = dict(sdk=len(legal), explicit_fail=1, accepted=len(legal)-1, fault=65537-len(legal),
                 outside_sdk=65536-len(legal), mnemonics=dict(Counter(legal.values())),
                 bitmap_sha256=sha256(mask).hexdigest())
    return mask, stats


def prepare(folder):
    # Bind the unit test to the instantiated V10 configuration.
    wrapper = (ROOT/'src/owned.v').read_text()
    assert "ppe_engine #(.ENHANCED(1'b1)) p(" in wrapper and 'if(i<N) begin' in wrapper
    assert 'bench #(.CPUS(1),.N(4),.EXTRA(2)) soc (' in (ROOT/'src/tt_um_haibara_ppe1_cplus.v').read_text()
    for name in RTL:
        shutil.copyfile(ROOT/'src'/name, folder/name)
    for name in FILES[1:]:
        shutil.copyfile(HERE/name, folder/name)
    profiles = {}
    for isa in EXPECTED:
        mask, profiles[isa] = words(isa)
        (folder/(isa+'.hex')).write_bytes(mask)

    # Restore a fault-side effect in a disposable copy only.
    bad = folder/'negative'
    bad.mkdir()
    raw = (folder/'ppe_engine.v').read_text()
    old = 'I_SAMPLE: if (imm[11:3] != 0)\n                            stop_fault();'
    new = "I_SAMPLE: if (imm[11:3] != 0)\n                            begin rx<=rx^8'h01; stop_fault(); end"
    assert raw.count(old) == 1
    (bad/'ppe_engine.v').write_text(raw.replace(old, new))
    for name in FORMAL[1:]:
        shutil.copyfile(folder/name, bad/name)
    script = (folder/'check.sby').read_text()
    assert 'depth 3\n' in script
    (bad/'mutation.sby').write_text('[options]\nmode bmc\nexpect fail\ndepth 3\n' +
                                    script[script.index('[engines]'):])
    return dict(profiles=profiles, negative_sha256=sha256((bad/'ppe_engine.v').read_bytes()).hexdigest())


def run(folder, log, *cmd):
    with (folder/log).open('w') as output:
        result = subprocess.run(cmd, cwd=folder, stdout=output, stderr=subprocess.STDOUT)
    text = (folder/log).read_text()
    if result.returncode:
        sys.exit(' '.join(cmd) + ' failed\n' + text[-2000:])
    return text


def proof(folder, task):
    negative = task == 'mutation'
    job = folder / (task if negative else 'check_'+task)
    for name in FORMAL:
        assert (folder/name).read_bytes() == (job/'src'/name).read_bytes()
    status = (job/'status').read_text().split()[0]
    assert status == ('FAIL' if negative else 'PASS')
    log = (job/'logfile.txt').read_text()
    model = (job/'model/design_smt2.smt2').read_text()
    assumptions = re.findall(r'^; yosys-smt2-assume (.*)$', model, re.M)
    assert len(assumptions) == 2 and all('$auto$formalff.cc:' in a for a in assumptions)
    data = dict(status=status, depth=3, clock_lowering=len(assumptions), environment_assumptions=0)
    if task == 'cover':
        labels = re.findall(r'^; yosys-smt2-cover \d+ (\w+)$', model, re.M)
        hits = re.findall(r'Reached cover statement in step (\d+) at ppe_engine: (\w+)', log)
        assert len(labels) == len(hits) == len(COVERS) and set(labels) == COVERS
        data['reached'] = {k: int(t) for t, k in hits}
    else:
        checks = re.findall(r'^; yosys-smt2-assert (.*)$', model, re.M)
        assert len(checks) == 11 and all('forward_properties.vh:' in a for a in checks)
        data['assertions'] = len(checks)
        if negative:
            failure, = re.findall(r'Assert failed in ppe_engine: forward_properties.vh:(\d+)\.', log)
            data['failed_check'] = (folder/'forward_properties.vh').read_text().splitlines()[int(failure)-1].strip()
            step, = re.findall(r'failed assertion .* step (\d+)', log)
            data['detected_step'] = int(step)
            assert (job/'engine_0/trace.vcd').stat().st_size > 1000
        else:
            assert 'successful proof by k-induction' in log
            data['method'] = 'k-induction'
    return data


def replay(folder):
    jobs = {}
    for test in ('exhaust', 'seal'):
        run(folder, test+'.compile', 'iverilog', '-g2012', '-s', test, '-DPPE_PORTABLE_RAM',
            '-o', test+'.vvp', *RTL, test+'.sv')
        jobs[test] = run(folder, test+'.log', 'vvp', '-N', test+'.vvp').splitlines()
    run(folder, 'sby.log', 'sby', '-f', '-j', '2', 'check.sby')
    for task in ('prove', 'cover'):
        jobs[task] = proof(folder, task)
    run(folder/'negative', 'sby.log', 'sby', '-f', 'mutation.sby')
    jobs['mutation'] = proof(folder/'negative', 'mutation')
    return jobs


def validate(data):
    jobs = data['jobs']
    assert set(jobs) == {'exhaust', 'seal', 'prove', 'cover', 'mutation'}
    assert jobs['exhaust'] == [f'PASS profile={p} accepted={n-1} fault={65537-n}'
                               for p, n in enumerate(EXPECTED.values())]
    assert jobs['seal'] == [SEAL]
    meta = dict(depth=3, clock_lowering=2, environment_assumptions=0)
    assert jobs['prove'] == dict(**meta, status='PASS', assertions=11, method='k-induction')
    assert jobs['cover'] == dict(**meta, status='PASS', reached=dict.fromkeys(COVERS, 2))
    assert jobs['mutation'] == dict(**meta, status='FAIL', assertions=11, detected_step=2,
                                    failed_check='assert(shared_data==$past(shared_data));')
    assert len(data['tools']) == 5 and all(data['tools'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--capture', type=Path, help='write logs and a record in a fresh directory')
    mode.add_argument('--replay', action='store_true', help='also run simulations and formal jobs')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        folder = args.capture.resolve() if args.capture else Path(tmp)/'work'
        folder.mkdir()
        sources = inputs()
        expected = prepare(folder)
        if args.capture:
            tools = [subprocess.check_output(cmd, stderr=subprocess.STDOUT, text=True).splitlines()[0]
                     for cmd in [('yosys','-V'), ('sby','--version'), ('boolector','--version'),
                                 ('iverilog','-V'), ('vvp','-V')]]
            data = dict(sources=sources, generated=expected, jobs=replay(folder), tools=tools)
        else:
            data = json.loads(RECORD.read_text())
            assert data['sources'] == sources and data['generated'] == expected
            if args.replay:
                assert replay(folder) == data['jobs']
        validate(data)
        assert inputs() == sources
        if args.capture:
            (folder/'summary.json').write_text(json.dumps(data, indent=2, sort_keys=True)+'\n')
        mode = 'capture' if args.capture else 'replay' if args.replay else 'record'
        print('PASS PPE', mode, '131072 profile/word pairs, SEAL restart, 11 assertions, 8 covers, RX mutation detected')


if __name__ == '__main__':
    if not __debug__:
        sys.exit('Enable Python assertions.')
    main()
