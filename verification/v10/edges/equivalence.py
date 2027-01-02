# SPDX-License-Identifier: Apache-2.0
"""Relational step proof for the V10 engine before and after front-end optimization.

Start at matched register state, with the uploaded length folded into the
effective last PC if no window was selected. Check reset from arbitrary register state (matching the
four unreset FIFO words and first input-sampler history) and one arbitrary subsequent transition. Only SRAM addresses
while disabled are unobservable. The assembled-top proof establishes the
state domain independently of the equivalence comparison.
"""
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from extract_pair import extract, expose, run

root, out = map(Path, sys.argv[1:3])
out.mkdir(parents=True)
for file in ('ppe_engine.v', 'ppe_sample_filter.v', 'sram_bb.v'):
    shutil.copyfile(root/'src'/file, out/file)
gold = out/'standard.v'
subprocess.run(['patch', '--batch', '--fuzz=0', '-s', '-o', gold, out/'ppe_engine.v',
                HERE/'before.diff'], check=True)
assert hashlib.sha256(gold.read_bytes()).hexdigest() == 'b4e643b5b81b151426a0b6a663ff07ef8eb55633aad1dbe7b4c9299788fc0612'
mods = extract(out)
state = {k: expose(m) for k, m in mods.items()}
assert state['gate'] == dict(state['gold'], fixed_window=1)
assert sum(state['gold'].values()) == 225
(out/'state.json').write_text(json.dumps(state, indent=2, sort_keys=True))
(out/'pair.json').write_text(json.dumps(dict(modules=mods)))
ports = {k: m['ports'] for k, m in mods.items()}
assert set(ports['gate']) == set(ports['gold']) | {'Q_fixed_window', 'D_fixed_window'}
# Unreset storage is related symbolically, never initialized to a constant.
# Queue payload is invalid when its count is zero. The external histories of
# corresponding synchronizers are shared. All other reset inputs are unrelated.
history = {'Q_first', 'Q_rx_a', 'Q_rx_b', 'Q_tx_a', 'Q_tx_b'}
def wire(name):
    return name.replace('.', '_')

def width(p):
    return '[%d:0] ' % (len(p['bits'])-1) if len(p['bits']) > 1 else ''

def step(reset):
    names, inputs, nets, checks = set(), [], [], []
    inst = []
    for k, group in ports.items():
        cons = []
        for name, spec in group.items():
            key = wire(name)
            if spec['direction'] == 'input':
                if name.startswith('Q_') and ((reset and name not in history) or name == 'Q_last'):
                    key = k+'_'+key
                if key not in names:
                    inputs.append('input '+width(spec)+key)
                    names.add(key)
            else:
                assert spec['direction'] == 'output'
                key = k+'_'+key
                assert key not in names
                nets.append('wire '+width(spec)+key+';')
                names.add(key)
            cons.append('.\\'+name+' ('+key+')')
        inst.append(k+' '+k+'_instance ('+',\n'.join(cons)+');')
    matched = """Q_length <= 256 && (!Q_running || (Q_length != 0 && Q_pc >= Q_base)) &&
          (Q_fixed_window ?
            (Q_base <= gold_Q_last && gold_Q_last < Q_length && gate_Q_last == gold_Q_last) :
            (Q_base == 0 && gold_Q_last == 255 && gate_Q_last == (Q_length[7:0] - 8'd1)))"""
    for name, spec in ports['gold'].items():
        peer = ports['gate'][name]
        assert spec['direction'] == peer['direction'] and len(spec['bits']) == len(peer['bits'])
        if spec['direction'] == 'input' or name == 'D_last':
            continue
        if reset and not name.startswith('D_'):
            continue
        expr = '(gold_{0} == gate_{0})'.format(wire(name))
        if name == 'sram.A_ADDR':
            expr = '(!gold_sram_A_MEN || '+expr+')'
        checks.append(expr)
    checks.append("""(gate_D_fixed_window ? (gate_D_last == gold_D_last) :
                 (gold_D_last == 255 && gate_D_last == (gold_D_length[7:0] - 8'd1)))""")
    if reset:
        checks.append('!gate_D_fixed_window && !gate_D_length && !gate_D_base && !gate_D_rx_count && !gate_D_tx_count && !gate_sram_A_MEN && !gold_sram_A_MEN')
    ante = '!rst_n' if reset else '('+matched+')'
    body = ('module check(\n'+',\n'.join(inputs)+',\noutput domain, output ok);\n' +
            '\n'.join(nets+inst)+'\nassign domain = '+ante+';\nassign ok = ' +
            ' &&\n'.join(checks)+';\nendmodule\n')
    label = 'reset' if reset else 'transition'
    (out/(label+'.v')).write_text(body)
    script = f'''read_json pair.json
read_verilog {label}.v
hierarchy -check -top check
flatten
opt
check -assert
sat -set domain 1 -show domain
sat -set domain 1 -prove ok 1 -show-inputs -show-outputs -dump_json {label}-fail.json
'''
    result = run(out, label, script)
    assert 'SAT solving finished - model found:' in result, 'empty input domain'
    assert 'no model found: SUCCESS!' in result, label+' mismatch'
    print('PASS', label, 'state bits', sum(state['gold'].values()), 'comparisons', len(checks))
step(True)
step(False)
