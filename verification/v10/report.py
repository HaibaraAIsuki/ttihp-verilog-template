# SPDX-License-Identifier: Apache-2.0
"""Count only completed jobs, with expected failures kept in separate columns."""
from collections import Counter
import csv
import json
from pathlib import Path
import re
import sys

d = Path(sys.argv[1])
expected = {
    'cpu': 'alignment_precise alignment_reach cpu_alu cpu_control cpu_goals cpu_memory '
           'cpu_negative cpu_other cpu_shift invariants_cover invariants_prove progress_cover '
           'progress_prove transfer',
    'mem': 'memory_cover memory_cpu memory_example memory_portable negative',
    'slots': 'mail_prove mail_cover launch_prove launch_cover',
    'history': 'history_cover history_prove register_cover register_prove',
    'link': 'top_chip',
    'top': 'top_chip',
    'rx': 'rx_cover rx_prove loop_cover loop_bmc',
    'progress': 'rank_enhanced rank_standard rank_reach cycle_prove cycle_cover',
    'edges/align': 'short_observe short_reach',
    'edges/bmc': 'pair_pad pair_table pair_mail',
    'joint/group': 'group_check group_reach',
}
if not (d/'mem/skip.log').exists():
    expected['mem'] += ' memory_macro memory_cpu_macro ppe_proof ppe_reach'
else:
    print('SKIP IHP functional RAM checks')
controls = {'cpu/cpu_negative', 'mem/negative'}
mutations = json.loads((d/'mutations/mutations.json').read_text())
targets = {'table': 'pair_table', 'mail': 'pair_mail', 'pad': 'pair_pad',
           'store': 'short_observe', 'wide': 'short_observe', 'load': 'transfer_read',
           'profile': 'top_glue'}
assert set(mutations) == targets.keys()
for tag, name in targets.items():
    expected['mutations/'+tag] = name
    controls.add('mutations/'+tag+'/'+name)
    assert (d/'mutations'/mutations[tag]['witness']).stat().st_size > 0
jobs = {group+'/'+task for group, tasks in expected.items() for task in tasks.split()}
actual = {str(s.parent.relative_to(d)) for s in d.rglob('status') if s.is_file()}
assert actual == jobs, (actual-jobs, jobs-actual)
out = []
counts = Counter()
for name in sorted(jobs):
    case = d/name
    config = (case/'config.sby').read_text()
    status = (case/'status').read_text().split()[0]
    log = (case/'logfile.txt').read_text()
    def field(key):
        v = re.findall('^'+key+r' (.*)$', config, re.M)
        return v[-1] if v else ''
    mode = field('mode')
    assert mode in {'prove', 'bmc', 'cover'}, name
    if name in controls:
        assert status == 'FAIL' and 'failed assertion' in log, name
        mode = 'negative'
    else:
        assert status == 'PASS', name
    if mode == 'cover':
        assert 'Reached cover statement in step' in log, name
    if mode == 'bmc':
        assert 'Reached cover statement in step' not in log, name
    counts[mode] += 1
    out.append([name, mode, status, field('depth'), field('skip'),
                config.split('[engines]\n')[1].splitlines()[0],
                log.count('Reached cover statement in step')])
with (d/'jobs.csv').open('w') as f:
    w = csv.writer(f)
    w.writerow(['task', 'type', 'status', 'depth', 'skip', 'solver', 'cover_hits'])
    w.writerows(out)

folder = d/'top/top_chip'
smt = (folder/'model/design_smt2.smt2').read_text()
assertions = len(re.findall('^; yosys-smt2-assert ', smt, re.M))
assumptions = re.findall(r'^; yosys-smt2-assume .*$', smt, re.M)
assert assertions >= 1007 and len(assumptions) == 1 and 'boot.vh' in assumptions[0]
assert 'successful proof by k-induction' in (folder/'logfile.txt').read_text()
assert 'PASS transition state bits 225' in (d/'edges.log').read_text()
assert 'PASS ordinary-mode one-step equality' in (d/'edges.log').read_text()
assert (d/'joint/group/witness.csv').stat().st_size > 200
summary = dict(jobs=counts, total=len(out), chip_assertions=assertions,
               cover_hits=sum(r[-1] for r in out if r[1]=='cover'),
               chip_assumptions=assumptions, vendor_models=not (d/'mem/skip.log').exists())
(d/'summary.json').write_text(json.dumps(summary, indent=2, sort_keys=True)+'\n')
print('PASS', json.dumps(summary, sort_keys=True))
