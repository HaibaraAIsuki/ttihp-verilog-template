#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Prove control safety with arbitrary memory latency and replay its negative controls."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
ROOT = HERE.parents[2]
RECORD = ROOT/'evidence/v10/retirement/stalls.json'
DEPS = [ROOT/'src/picorv32.v', ROOT/'src/owned.v',
        ROOT/'verification/v10/cpu/generate.py', ROOT/'verification/v10/cpu/cpu.sv',
        BASE/'gen.py', BASE/'contract.py', BASE/'observe.vh', BASE/'rejected.vh',
        BASE/'dispatch.sby', HERE/'run.py', HERE/'bridge.vh', HERE/'covers.vh']
EXTRA = ['saved.vh', 'bridge.vh', 'covers.vh']
SOURCES = ['cpu.v', 'observe.vh', 'contract.vh', 'model.vh', 'rejected.vh', *EXTRA]
JOBS = ['prove', 'cover', 'writeback', 'fetch', 'cache']
# These edits are made to three separate copies of the generated core.
MUTATIONS = {
    'writeback': ('latched_store <= !instr_fence;', 'latched_store <= 1;',
                  'rejected.vh', 'assert(!trap && !cpuregs_write && no_data_issue);'),
    'fetch': ('(!CATCH_MISALIGN || COMPRESSED_ISA || ENABLE_IRQ || !next_pc[1]);',
              "1'b1;", 'bridge.vh', 'assert(!mem_la_write && mem_la_read==(resetn && !next_pc[1]));'),
    'cache': ('instr_fence <= 0;\n\t\tend',
              'instr_fence <= 0;\n\t\tend else if (mem_valid && !mem_instr && !mem_ready) instr_fence <= 0;',
              'bridge.vh', 'assert(instr_fence==is_fence);')
}


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def once(text, old, new):
    assert text.count(old) == 1, old
    return text.replace(old, new)


def inputs():
    return {str(p.relative_to(ROOT)): digest(p) for p in DEPS}


def prepare(folder):
    subprocess.run([sys.executable, '-IB', BASE/'gen.py', ROOT, folder], check=True)
    # Remove both the known board acknowledgement rule and the corresponding
    # ready assertions. Neither valid nor ready is tied to the other.
    observer = folder/'observe.vh'
    raw = observer.read_text()
    for part in ('probe_ack=0,', '    probe_ack<=resetn && mem_valid && !probe_ack;\n',
                 '    if(probe_seen) assume(mem_ready==probe_ack);\n',
                 '        if(mem_ready) assert(mem_valid);\n', ' && !mem_ready'):
        raw = once(raw, part, '')
    assert raw.count('assume(') == 1 and 'if(!probe_seen) assume(!resetn);' in raw
    observer.write_text(raw + '\n`include "bridge.vh"\n`include "covers.vh"\n')
    contract = folder/'contract.vh'
    raw = once(contract.read_text(), ' && !mem_ready', '')
    contract.write_text(raw)
    # The final part of the contract contains decoder classes and immediates.
    # Reuse exactly these checks while a data request may be held forever.
    at = raw.index('            `BOUND(!instr_rdcycle')
    assert raw.count('`BOUND(') == 69 and raw[at:].count('`BOUND(') == 55
    (folder/'saved.vh').write_text(raw[at:])
    for path in (HERE/'bridge.vh', HERE/'covers.vh'):
        shutil.copyfile(path, folder/path.name)
    rejected = folder/'rejected.vh'
    raw = once(rejected.read_text(), 'fence_done<=resetn && fence_exec;',
               'fence_done<=resetn && (fence_exec || (fence_done && !launch_next_insn));')
    rejected.write_text(once(raw, 'if(fence_done) assert(cpu_state==cpu_state_fetch);',
                             '''assert(reg_next_pc==pc+4);
            if(fence_done) assert(cpu_state==cpu_state_fetch);
            if(fence_done && launch_next_insn) assert(next_pc==pc+4);
            if(mem_valid) assert(mem_addr==pc+4);'''))
    config = once((folder/'dispatch.sby').read_text(), 'prove: depth 12', 'prove: depth 8')
    config = config.rstrip() + '\n' + '\n'.join(EXTRA) + '\n'
    (folder/'wait.sby').write_text(config)
    # Keep identical script, source list and clock lowering for the controls.
    negative = '[options]\nmode bmc\ndepth 16\nexpect fail\n' + config[config.index('[engines]'):]
    for name, (old, new, _, _) in MUTATIONS.items():
        dst = folder/name
        dst.mkdir()
        (dst/'bad.sby').write_text(negative)
        for src in SOURCES:
            text = (folder/src).read_text()
            (dst/src).write_text(once(text, old, new) if src == 'cpu.v' else text)
    labels = set()
    for name in SOURCES:
        for label in re.findall(r'^\s*(\w+): cover\(', (folder/name).read_text(), re.M):
            assert label not in labels
            labels.add(label)
    assert len(labels) == 36
    generated = {str(f.relative_to(folder)): digest(f) for f in
                 [folder/p for p in [*SOURCES, 'wait.sby']] +
                 [folder/k/p for k in MUTATIONS for p in ('bad.sby', 'cpu.v')]}
    return labels, generated


def verify_job(folder, name, labels):
    bad = name in MUTATIONS
    base = folder/name if bad else folder
    job = base/('bad' if bad else 'wait_'+name)
    for key in SOURCES:
        assert digest(job/'src'/key) == digest(base/key), (name, key)
    log = (job/'logfile.txt').read_text()
    status = (job/'status').read_text().split()[0]
    assert status == ('FAIL' if bad else 'PASS'), name
    model = (job/'model/design_smt2.smt2').read_text()
    assumptions = re.findall(r'^; yosys-smt2-assume (.*)$', model, re.M)
    assert len(assumptions) == 2
    assert sum('$auto$formalff.cc:' in a for a in assumptions) == 1
    line, = re.findall(r' observe\.vh:(\d+)\.', '\n'.join(assumptions))
    assert (base/'observe.vh').read_text().splitlines()[int(line)-1].strip() == 'if(!probe_seen) assume(!resetn);'
    result = dict(status=status, reset_assumptions=1, clock_lowering=1)
    if name == 'cover':
        targets = re.findall(r'^; yosys-smt2-cover \d+ (\w+)$', model, re.M)
        hits = re.findall(r'Reached cover statement in step (\d+) at picorv32: (\w+)', log)
        assert len(targets) == len(hits) == len(labels)
        assert set(targets) == {k for t, k in hits} == labels
        result['reached'] = {k:int(t) for t, k in hits}
        result['depth'] = 40
    else:
        assertions = re.findall(r'^; yosys-smt2-assert (.*)$', model, re.M)
        assert len(assertions) == 232, len(assertions)
        for src, n in [('contract.vh',69), ('saved.vh',55)]:
            assert sum(' '+src+':' in a for a in assertions) == n, src
        result.update(assertions=len(assertions), depth=16 if bad else 8)
        if bad:
            src, check = MUTATIONS[name][2:]
            fails = re.findall(r'Assert failed in picorv32: (\w+\.vh):(\d+)\.', log)
            assert any(where==src and check in (base/where).read_text().splitlines()[int(i)-1]
                       for where,i in fails), (name, fails)
            assert (job/'engine_0/trace.vcd').stat().st_size > 1000
            steps = set(map(int,re.findall(r'failed assertion .* step (\d+)', log)))
            assert len(steps) == 1 and 0 < min(steps) < 16
            result.update(expected_failure=check, detected_step=min(steps))
        else:
            assert 'successful proof by k-induction' in log
    return result


def run(folder, labels):
    env = os.environ.copy()
    env.pop('ABC', None)
    for base, config in [(folder,'wait.sby')] + [(folder/k,'bad.sby') for k in MUTATIONS]:
        with (base/'sby.log').open('w') as out:
            subprocess.run(['sby','-f','-j','2',config], cwd=base, env=env, check=True,
                           stdout=out, stderr=subprocess.STDOUT)
    return {name: verify_job(folder,name,labels) for name in JOBS}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--capture', type=Path, help='write to a fresh directory')
    group.add_argument('--replay', action='store_true', help='run proof, covers and negative controls again')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        folder = args.capture.resolve() if args.capture else Path(tmp)/'check'
        src = inputs()
        labels, generated = prepare(folder)
        if args.capture:
            tools = [subprocess.check_output(cmd,text=True).splitlines()[0] for cmd in
                     (['yosys','-V'],['sby','--version'],['boolector','--version'])]
            data = dict(sources=src, generated=generated, tools=tools, jobs=run(folder,labels))
        else:
            data = json.loads(RECORD.read_text())
            assert src == data['sources'] and generated == data['generated']
            if args.replay:
                replayed = run(folder, labels)
                assert replayed == data['jobs']
        jobs = data['jobs']
        assert set(jobs) == set(JOBS)
        for name, record in jobs.items():
            assert record['reset_assumptions'] == record['clock_lowering'] == 1
            assert record['status'] == ('FAIL' if name in MUTATIONS else 'PASS')
            assert record['depth'] == (40 if name=='cover' else 8 if name=='prove' else 16)
            if name in MUTATIONS:
                assert record['expected_failure'] == MUTATIONS[name][3]
                assert 0 < record['detected_step'] < 16
            if name != 'cover':
                assert record['assertions'] == 232
        reached = jobs['cover']['reached']
        assert set(reached) == labels and all(0<t<40 for t in reached.values())
        assert inputs() == src
        if args.capture:
            (folder/'summary.json').write_text(json.dumps(data,indent=2,sort_keys=True)+'\n')
        mode = 'capture' if args.capture else 'replay' if args.replay else 'record'
        print('PASS arbitrary-ready dispatch', mode, jobs['prove']['assertions'], 'assertions,',
              len(reached), 'covers,', len(MUTATIONS), 'negative controls')


if __name__ == '__main__':
    if not __debug__:
        sys.exit('Enable Python assertions.')
    main()
