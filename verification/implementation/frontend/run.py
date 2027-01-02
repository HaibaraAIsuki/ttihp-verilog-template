#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Cross-check the exact production word network against a second elaboration."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
NET = ROOT/'evidence/v10/netlist'
sys.path.insert(0, str(HERE))
from cut import CPU, TOP, generate, load


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(root, log, *args):
    with (root/log).open('w') as f:
        subprocess.run(args, cwd=root, check=True, stdout=f, stderr=subprocess.STDOUT)
    return (root/log).read_text()


def versions():
    def lines(*cmd):
        return subprocess.check_output(cmd, text=True).strip().splitlines()
    return dict(yosys=lines('yosys', '-V')[0], sby=lines('sby', '--version')[0],
                slang=lines('yosys', '-m', 'slang', '-Q', '-T', '-p', 'slang_version')[-2:],
                boolector=lines('boolector', '--version')[0],
                abc=lines('yosys-abc', '-c', 'version')[-1])


def inputs(net):
    cap = load(net/'capture/replay.json')
    word = load(net/'word/proof.json')
    assert word['capture'] == digest(net/'capture/replay.json')
    src = {k: v for k, v in cap['inputs'].items() if k.startswith('src/')}
    assert src == {f'src/{p.name}': digest(p) for p in (ROOT/'src').iterdir() if p.is_file()}
    names = sources()
    assert all(n in src for n in names)
    scripts = {name: digest(HERE/name) for name in (
        'run.py', 'cut.py', 'invariant.svh', 'observe.svh', 'prove.ys', 'witnesses.json')}
    return dict(capture=word['capture'], word=cap['outputs']['word.json'],
                terms=word['evidence']['terms.json'], scripts=scripts, order=names)


def sources():
    text = (ROOT/'info.yaml').read_text()
    block, = re.findall(r'^  source_files:\n((?:  - [\w.]+\.v\n)+)pinout:', text, re.M)
    names = ['src/'+x.split()[1] for x in block.splitlines()]
    assert len(names) == len(set(names)) == 11 and names[0] == f'src/{TOP}.v'
    return names


def decode(d, parser):
    d.mkdir()
    src = (ROOT/'src/picorv32.v').read_text()
    assert src.count('`ifdef FORMAL') == 2
    src = src.replace('`ifdef FORMAL', '`ifdef OMIT_UPSTREAM_CHECKER')
    observer = ''.join((HERE/name).read_text() for name in ('invariant.svh', 'observe.svh'))
    (d/'core.sv').write_text(src.replace('endmodule', observer+'\nendmodule', 1))
    if parser == 'native':
        commands = ('read -formal -sv core.sv\n'
                    'chparam -set ENABLE_COUNTERS 0 -set ENABLE_COUNTERS64 0 picorv32')
    else:
        assert parser == 'slang'
        commands = ('plugin -i slang\n'
                    'read_slang --top picorv32 -G ENABLE_COUNTERS=0 -G ENABLE_COUNTERS64=0 core.sv')
    (d/'choices.sby').write_text(f"""[tasks]
prove
cover
[options]
prove: mode prove
cover: mode cover
cover: depth 40
[engines]
prove: abc pdr
cover: smtbmc boolector
[script]
{commands}
prep -top picorv32
[files]
core.sv
""")
    run(d, 'run.log', 'sby', '-f', 'choices.sby')
    for name, expect in [('prove', {'assume': 1, 'assert': 2}), ('cover', dict(assume=1, cover=13))]:
        base = d/('choices_'+name)
        il = (base/'model/design_prep.il').read_text()
        counts = Counter(re.findall(r'^  cell \$(assume|assert|cover) ', il, re.M))
        assert counts == expect
        status = (base/'PASS').read_text()
        if name == 'prove':
            assert 'engine_0 (abc pdr) returned PASS' in status
        else:
            assert 'engine_0 (smtbmc boolector) returned pass' in status
            reached = sorted(map(int, re.findall(r'reached cover statement .* step (\d+)', status)))
            assert len(reached) == 13 and max(reached) < 40
    return dict(job=digest(d/'choices.sby'), observed=digest(d/'core.sv'),
                assumptions=1, pdr=2, covers=reached)


def elaborate(d):
    # Relative inputs keep the second elaboration independent of the archived JSON.
    src = d/'src'
    src.mkdir()
    for name in sources():
        shutil.copyfile(ROOT/name, d/name)
    (d/'read.ys').write_text(f"""read_slang --top {TOP} -DSYNTHESIS {' '.join(sources())}
hierarchy -check -top {TOP}
proc
flatten
memory_collect
memory_map
opt_clean
check -assert
stat
write_json word.json
""")
    run(d, 'read.log', 'yosys', '-Q', '-m', 'slang', '-s', 'read.ys')


def negative(d):
    vectors = load(HERE/'witnesses.json')
    assert set(vectors) == {'trap_shift', 'no_load'}
    labels = load(d/'names.json')
    script = ['read_rtlil merged.il', 'hierarchy -check -top compare']
    expected = []
    for tag, vector in vectors.items():
        assert re.fullmatch('[0-9a-f]{890}', vector)
        raw = int(vector, 16)
        paths = [('mem_do_rinst', 0), ('mem_do_rdata', 0)] if tag == 'trap_shift' else [
            ('mem_wordsize', 0), ('mem_wordsize', 1)]
        bits = [labels.index([[CPU+k, j]]) for k, j in paths]
        for mode in (0, 1):
            script.append(f"eval -set data 3492'h{raw % (1<<3492):x} -set held 68'h{raw>>3492:x} "
                          f"-set mode {mode} -show diff -show eligible -show released -show bad")
            expected.append(sum(1 << b for b in bits))
    (d/'controls.ys').write_text('\n'.join(script)+'\n')
    result = run(d, 'controls.log', 'yosys', '-s', 'controls.ys')
    def values(name):
        return [int(s, 2) for s in re.findall(r"Eval result: \\"+name+r" = \d+'([01]+)\.", result)]
    assert values('diff') == expected
    assert values('eligible') == values('bad') == [0]*4 and values('released') == [1]*4
    return {tag: [j for j in range(3888) if val >> j & 1]
            for tag, val in zip(vectors, expected[::2], strict=True)}


def main_proof(net, d):
    d.mkdir(parents=True)
    meta = inputs(net)
    assert digest(net/'capture/word.json') == meta['word']
    assert digest(net/'word/terms.json') == meta['terms']
    checks = {p: decode(d/p, p) for p in ['native', 'slang']}
    print('PASS decode for both frontends', flush=True)
    elaborate(d)
    mapping = generate(net, d)
    shutil.copyfile(HERE/'prove.ys', d/'prove.ys')
    run(d, 'encode.log', 'yosys', '-s', 'prove.ys')
    invalid = negative(d)
    print('PASS excluded states reproduced with raw and guarded latches', invalid, flush=True)
    abc = 'read_aiger signal.aig; print_stats; dprove -T 420'
    result = run(d, 'prove.log', 'yosys-abc', '-c', abc)
    assert re.search(r'i/o =\s*3561/\s*1\s+lat =\s*0', result)
    assert re.search(r'^UNSATISFIABLE\s+Time', result, re.M)
    summary = dict(inputs=meta, versions=versions(), checks=checks, mapping=mapping,
                   invalid=invalid, abc=abc, result='UNSATISFIABLE',
                   hashes={x: digest(d/x) for x in ['word.json', 'names.json', 'read.ys',
                                                    'operators.json', 'compare.v', 'signal.aig']})
    (d/'summary.json').write_text(json.dumps(summary, indent=2)+'\n')
    return summary


def review(net, summary, replay):
    assert summary['inputs'] == inputs(net)
    m = summary['mapping']
    assert len(m['macros']) == 6
    assert m == dict(input_bits=147, compare_bits=3819, posedge=3095, negedge=24,
                     asynchronous=2, boundary=698, omitted=226, latches=68, macros=m['macros'])
    assert summary['result'] == 'UNSATISFIABLE'
    assert set(summary['checks']) == {'native', 'slang'}
    for c in summary['checks'].values():
        assert c['pdr'] == 2 and c['assumptions'] == 1 and c['covers'] == [2]+[7]*9+[9]*3
    assert summary['invalid'] == {'trap_shift': [1481, 1564], 'no_load': [1566, 1567]}
    assert all(re.fullmatch('[0-9a-f]{64}', s) for s in summary['hashes'].values())
    if replay:
        with TemporaryDirectory() as temp:
            root = Path(temp)
            for parser, record in summary['checks'].items():
                assert decode(root/parser, parser) == record
            elaborate(root)
            assert digest(root/'word.json') == summary['hashes']['word.json']
    print('PASS two frontends, 3819 cut points, guarded and raw width behavior, two counterexamples')


if __name__ == '__main__':
    if not __debug__:
        sys.exit('Enable assertions')
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--capture', type=Path, nargs=2, metavar=('NET', 'OUTPUT'))
    group.add_argument('--replay', action='store_true', help='also rerun both decode proofs and elaborate Slang')
    args = parser.parse_args()
    if args.capture:
        net, dest = [x.resolve() for x in args.capture]
        review(net, main_proof(net, dest), False)
    else:
        review(NET, load(NET/'frontend.json'), args.replay)
