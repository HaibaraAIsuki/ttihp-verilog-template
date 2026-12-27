# SPDX-License-Identifier: Apache-2.0
"""Compare one complete PPE transition against the V9.2 release using Yosys SAT.

Run in the project repository. The optional second positional argument names
a fresh directory to retain scripts, logs, source snapshots and SAT witnesses.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

BASE = '8e3a8f66043337175d456f6d170028d4cef9f36b'
FILES = ['ppe_engine.v', 'ppe_sample_filter.v', 'sram_bb.v']


def reference(filename):
    return subprocess.check_output(['git', 'show', BASE + ':src/' + filename])


def replace_once(src, old, new):
    assert src.count(old) == 1, old
    return src.replace(old, new)


def yosys(folder, name, script):
    (folder / (name + '.ys')).write_text(script)
    subprocess.run(['yosys', '-ql', name + '.log', name + '.ys'], cwd=folder, check=True)
    return (folder / (name + '.log')).read_text()


def expose_state(module):
    """Replace every DFF by its current-state input and next-state output."""
    ports = module['ports']
    wires = module['netnames']
    cells = module['cells']
    states = {}
    for instance, cell in list(cells.items()):
        if cell['type'] != '$dff':
            continue
        pins = cell['connections']
        assert pins['CLK'] == ports['clk']['bits']
        assert int(cell['parameters']['CLK_POLARITY'], 2) == 1
        # Use the shallowest wire name when filter ports alias engine signals.
        labels = [n for n, w in wires.items() if not w['hide_name'] and w['bits'] == pins['Q']]
        label = min(labels, key=lambda n: (n.count('.'), n))
        assert label not in states
        states[label] = len(pins['Q'])
        for pin, direction in [('Q', 'input'), ('D', 'output')]:
            port = pin + '_' + label
            assert port not in ports and port not in wires
            ports[port] = {'direction': direction, 'bits': pins[pin]}
            wires[port] = {'hide_name': 0, 'bits': pins[pin], 'attributes': {}}
        del cells[instance]
    assert len(states) == 39 and sum(states.values()) == 211
    assert len({x for n in states for x in ports['Q_' + n]['bits']}) == 211
    assert ports['sram.A_DOUT']['direction'] == 'input'
    assert len(ports['sram.A_DOUT']['bits']) == 16
    for n in ['A_MEN', 'A_WEN', 'A_REN', 'A_ADDR', 'A_DIN']:
        assert ports['sram.' + n]['direction'] == 'output'
    return states


def check(folder, src, mutation):
    folder.mkdir()
    (folder / 'variant.v').write_text(src)
    yosys(folder, 'prepare', '''
read_verilog ../sram_bb.v ../ppe_sample_filter.v ../ppe_engine.v
rename ppe_engine gold
read_verilog variant.v
rename ppe_engine gate
proc
flatten
select -assert-count 2 */c:sram
expose -evert */c:sram
opt_clean
check -assert
write_json flat.json
''')
    design = json.loads((folder / 'flat.json').read_text())
    mods = {name: design['modules'][name] for name in ['gold', 'gate']}
    state = expose_state(mods['gold'])
    assert state == expose_state(mods['gate'])
    assert set(mods['gold']['ports']) == set(mods['gate']['ports'])
    (folder / 'state.json').write_text(json.dumps(state, sort_keys=True, indent=2))
    (folder / 'transition.json').write_text(json.dumps({'modules': mods}))
    how = '-falsify' if mutation else '-verify'
    run = f'''
read_json transition.json
check -assert
miter -equiv -make_outputs -flatten gold gate compare
hierarchy -check -top compare
opt
check -assert
stat
sat {how} -prove trigger 0 -show-ports
'''
    report = yosys(folder, 'prove', run)
    if mutation:
        assert 'SAT proof finished - model found: FAIL!' in report
        print('Detected mutation', folder.name)
    else:
        assert 'SAT proof finished - no model found: SUCCESS!' in report
        print('PASS: all PPE outputs, SRAM inputs and 211 next-state bits agree')


def run(root, output):
    print(subprocess.check_output(['yosys', '-V'], text=True).strip())
    for name in FILES:
        src = reference(name)
        (output / name).write_bytes(src)
        actual = (root / 'src' / name).read_bytes()
        if name != 'ppe_engine.v':
            assert src == actual, name
        print(name, 'SHA-256', sha256(actual).hexdigest())
    engine = (root / 'src' / 'ppe_engine.v').read_text()
    check(output / 'actual', engine, False)
    # Controls change only the local copy made for each negative check.
    controls = [
        ('self_branch', 'target_changed = target_pc != pc[7:0]', "target_changed = 1'b1"),
        ('restart', 'append_ok || launch ||', 'append_ok ||'),
        ('address', 'next_fetch = next_pc[7:0]', 'next_fetch = pc[7:0]'),
    ]
    for label, before, after in controls:
        check(output / label, replace_once(engine, before, after), True)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Python assertions are required')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('candidate_root', type=Path, nargs='?', default=Path.cwd())
    parser.add_argument('save_as', type=Path, nargs='?')
    args = parser.parse_args()
    if args.save_as:
        args.save_as.mkdir()
        run(args.candidate_root, args.save_as)
    else:
        with TemporaryDirectory() as folder:
            run(args.candidate_root, Path(folder))
