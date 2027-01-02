#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Fail closed on missing jobs, weak outcomes or an unexpected checker interface."""
import hashlib
import json
from pathlib import Path
import re
import sys

assert __debug__
out = Path(sys.argv[1])
dispatch = ['dispatch_prove', 'dispatch_cover']
checks = ['effect_' + k for k in 'alu shift data ctrl other misdirect goals mutate'.split()]
witnesses = {'dispatch_cover': 27, 'effect_goals': 64}
jobs = {}
contract = (out / 'contract.vh').read_bytes()
assert contract.count(b'`BOUND(') == 69
for name in dispatch + checks:
    folder = out / name
    status = (folder/'status').read_text().split()[0]
    log = (folder/'logfile.txt').read_text()
    assert status == ('FAIL' if name == 'effect_mutate' else 'PASS'), name
    assert (folder/'src/contract.vh').read_bytes() == contract
    for f in ['cpu.v', 'model.vh', 'observe.vh' if name in dispatch else 'effect_check.vh']:
        assert (folder/'src'/f).read_bytes() == (out/f).read_bytes(), f
    model = (folder/'model/design_smt2.smt2').read_text()
    assume = re.findall(r'^; yosys-smt2-assume (.+)$', model, re.M)
    # SBY lowers the single positive clock to one transition per solver step.
    clocks = [x for x in assume if '$auto$formalff.cc:' in x]
    assert len(clocks) == 1, name
    env = [x for x in assume if x not in clocks and 'contract.vh:' not in x]
    assert len(env) == (2 if name in dispatch else 3 if name == 'effect_goals' else 4), name
    n = sum('contract.vh:' in x for x in assume)
    assert n == (0 if name in dispatch else 69)
    assertions = re.findall(r'^; yosys-smt2-assert (.+)$', model, re.M)
    if name == 'dispatch_prove':
        assert sum('contract.vh:' in x for x in assertions) == 69
        assert len(assertions) >= 113 and 'successful proof by k-induction' in log
    elif name not in witnesses:
        assert len(assertions) >= 23
    entry = dict(status=status,assertions=len(assertions),environment=len(env),
                 boundary_assumptions=n,clock_lowering=len(clocks))
    if name in dispatch:
        assert (folder/'src/rejected.vh').read_bytes() == (out/'rejected.vh').read_bytes()
    if name in witnesses:
        hits = re.findall(r'Reached cover statement in step (\d+) at picorv32: (\w+)',log)
        assert len(hits) == len({h for _,h in hits}) == witnesses[name], (name,len(hits))
        entry['reached'] = {h:int(t) for t,h in hits}
        if name == 'dispatch_cover':
            labels = set(re.findall(r'^\s*(\w+): cover\(', (out/'rejected.vh').read_text(), re.M))
            assert labels | {'cached','direct'} == set(entry['reached'])
    if name == 'effect_mutate':
        bad = re.findall(r'Assert failed in picorv32: effect_check.vh:(\d+)\.',log)
        assert bad and all('assert(content==' in (out/'effect_check.vh').read_text().splitlines()[int(x)-1]
                           for x in bad), bad
        assert (folder/'engine_0/trace.vcd').stat().st_size > 100
        entry['expected'] = 'FAIL at actual register value comparison'
    jobs[name] = entry
replays = (out/'jumps.log').read_text()
assert replays.count('trap opcode=') == 36
assert replays.count('stopped at 00000008') == 7 and replays.count('stopped at 00000004') == 22
result = dict(jobs=jobs, contract_sha256=hashlib.sha256(contract).hexdigest(),
              inputs_sha256=hashlib.sha256((out/'inputs.sha256').read_bytes()).hexdigest(),
              directed=36)
(out/'summary.json').write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
print('PASS dispatch induction, 6 bounded instruction classes, 91 cover targets, '
      '36 directed runs and a detected register mutation')
