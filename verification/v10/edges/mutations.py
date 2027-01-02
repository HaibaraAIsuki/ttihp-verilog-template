# SPDX-License-Identifier: Apache-2.0
"""Check that reverting each fix, or reducing capability, yields a real counterexample."""
import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT, RESULTS = [Path(s).resolve() for s in sys.argv[1:3]]
RESULTS.mkdir(parents=True)
# Only change a temporary copy. Each run must produce a failing assertion
# and a waveform. Parse errors, timeouts or solver failures never count.
variants = {
    'table': ('ppe_engine', 'if (!in_exec)\n                    stop_fault();',
              'if (!in_exec && !guard_hit)\n                    stop_fault();', 'boundary.sv'),
    'mail': ('owned', '.hide(fault[3:0])', ".hide(4'b0000)", 'fixture.sv'),
    'pad': ('router', 'mapped[15:8] <= selected_data[15:8] |',
            'mapped[15:8] <= selected_data[15:8] | 8\'b0 &', 'release.sv'),
    'store': ('picorv32', 'mem_do_wdata && !ppe_bad_alignment;', 'mem_do_wdata;', 'short.vh'),
    'load': ('picorv32', 'mem_do_rdata && !ppe_bad_alignment;', 'mem_do_rdata;', 'invariants.vh'),
    'wide': ('owned', 'wide<={2{d[0]}};', 'wide<={2{~d[0]}};', 'short.vh'),
    'profile': ('owned', ".ENHANCED(1'b1)", '.ENHANCED(i<2)', 'glue.vh'),
}


def check(tag, module, old, new, property_file):
    dest = RESULTS/tag
    base = dest/'mutant'
    shutil.copytree(ROOT/'src', base/'src')
    path = base/'src'/(module+'.v')
    before = path.read_text()
    assert before.count(old) == 1
    path.write_text(before.replace(old, new))
    digest = hashlib.sha256(path.read_bytes()).hexdigest()

    def generate(file):
        subprocess.run([sys.executable, '-IB', file, base], cwd=dest, check=True)

    def copy(*files):
        for file in files:
            shutil.copy(file, dest)

    if tag in {'store', 'wide'}:
        generate(HERE/'align/short.py')
        copy(HERE/'align/short.sby', HERE/'align/short.vh')
        suite, task = 'short', 'observe'
    elif tag == 'load':
        generate(HERE.parent/'cpu/generate.py')
        copy(HERE.parent/'cpu/transfer.vh')
        plan = (HERE.parent/'cpu/transfer.sby').read_text()
        plan = '[tasks]\nread\n'+plan.replace('mode prove', 'mode bmc\ndepth 18')
        (dest/'transfer.sby').write_text(plan.replace('abc pdr', 'smtbmc boolector'))
        suite, task = 'transfer', 'read'
    elif tag == 'profile':
        generate(HERE.parent/'top/prepare.py')
        suite, task = 'top', 'glue'
        plan = dest/'top.sby'
        plan.write_text(plan.read_text().replace('mode prove', 'mode bmc'))
    else:
        generate(HERE/'fixture.py')
        copy(base/'src/router.v', HERE/'pair.sby', HERE/'release.sv', HERE/'table/boundary.sv')
        suite, task = 'pair', tag
    log = dest/'negative.log'
    with log.open('w') as f:
        run = subprocess.run(['sby', '-f', suite+'.sby', task], stdout=f, stderr=subprocess.STDOUT, cwd=dest)
    report = log.read_text()
    job = dest/(suite+'_'+task)
    assert run.returncode == 2 and 'DONE (FAIL, rc=2)' in report, log
    assert (job/'status').read_text().split()[0] == 'FAIL'
    trace = job/'engine_0/trace.vcd'
    assert trace.stat().st_size > 0
    reason = [s for s in report.splitlines() if 'Assert failed' in s and property_file+':' in s]
    assert reason, log
    cycles = [int(n) for n in re.findall(r'Checking assertions in step (\d+)', report)]
    print('DETECTED', tag, 'step', max(cycles), reason[0].split('Assert failed')[-1][:120], flush=True)
    return dict(source=path.name, sha256=digest, step=max(cycles), failures=reason,
                witness=str(trace.relative_to(RESULTS)))


if __name__ == '__main__':
    cases = sys.argv[3:] or variants
    results = {tag: check(tag, *variants[tag]) for tag in cases}
    (RESULTS/'mutations.json').write_text(json.dumps(results, indent=2)+'\n')
