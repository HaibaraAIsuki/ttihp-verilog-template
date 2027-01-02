#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Link the synthesis replay, initial predicate, combinational checks and gate replays."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
from xml.etree import ElementTree

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ARCHIVE = ROOT/'evidence/v10'
sys.path.insert(0, str(HERE))
from hosted import COMMON, QUAD, TOP


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def public(folder):
    root = ElementTree.parse(folder/'test/results.xml')
    assert not any(x.tag in ('failure', 'skipped', 'error') for x in root.iter())
    seed, = [int(x.get('value')) for x in root.iter('property') if x.get('name') == 'random_seed']
    cases = list(root.iter('testcase'))
    assert [x.get('name') for x in cases] == COMMON+QUAD
    durations = {x.get('name'): float(x.get('sim_time_ns')) for x in cases}
    assert min(durations.values()) > 0
    for name in ('test.py', 'b601.py', 'tb.v', 'Makefile', 'b601.code', 'fast.code', 'quad.code'):
        assert sha(folder/'test'/name) == sha(ROOT/'test'/name), name
    return dict(seed=seed, duration_ns=durations)


def edges(folder, rtl):
    result = {}
    for key, length in [('mail', 0), ('pad', 16), ('table', 48)]:
        src = folder/'edges'/key
        log = src/('replay.log' if key != 'mail' else ('rtl.log' if rtl else 'gl.log'))
        text = log.read_text()
        assert '$finish called at' in text and 'FATAL' not in text and 'ERROR' not in text
        success, = [s for s in text.splitlines() if s.startswith('PASS ')]
        pin_events = [' '.join(s.split()) for s in text.splitlines() if s.startswith('tick ')]
        assert len(pin_events) == length
        result[key] = dict(boot=sha(src/'boot.hex'), events=pin_events, verdict=success)
    return result


def compare(net, source=True):
    p = read(net/'physical.json')
    cell = read(net/'capture/cells/model.json')
    cap = read(net/'capture/replay.json')
    cec = read(net/'cec/proof.json')
    bridge = cec['physical_bridge']
    assert cec['models'] == sha(net/'physical.json')
    assert cec['cell_tests_sha256'] == sha(net/'capture/cells/model.json')
    assert cell['total'] == 826
    assert cec['capture_sha256'] == sha(net/'capture/replay.json')
    assert cec['input_count'] == p['independent_sources'] == 3235
    assert cec['output_count'] == 9963 and p['identical_observations'] == 9962
    assert bridge['nets'] == bridge['net_bijection'] == 33256
    assert bridge['verified_connections'] == bridge['connected_pin_bits'] == 107411
    assert p['baseline'].items() <= bridge.items()
    assert p['baseline']['state_elements'] == p['optimized']['state_elements'] == 3094
    assert bridge['synthesis_netlist_sha256'] == cap['outputs'][TOP+'.nl.v']
    assert bridge['synthesis_json_sha256'] == cap['outputs'][TOP+'.nl.v.json']
    assert p['clock_assumption'] == 'clk is driven (not Z)'
    nc = p['negative_control']
    assert (nc['endpoint'], nc['unmodified'], nc['mutated']) == ('PIN/uio_oe[0]', 'X', '0')
    ref = read(HERE/'duty/reference.json')
    assert cap['revision'] == ref['PDK'] and cap['image'] == ref['container']
    rtl = {k: v for k, v in cap['inputs'].items() if k.startswith('src/')}
    assert rtl == {f'src/{f.name}': sha(f) for f in (ROOT/'src').iterdir() if f.is_file()}
    verdicts = {}
    for item in cec['proofs']:
        name = item['log']
        if source:
            body = (net/'cec'/name).read_text()
            if item['negative']:
                assert 'Networks are NOT EQUIVALENT.' in body and 'Output o9265:' in body
            else:
                assert 'Networks are equivalent.' in body
        verdicts[name] = (item['negative'], item['expected_flip'])
    assert len(cec['proofs']) == 4
    assert verdicts == {'legal-dff.log': (False,None), 'dff-mapped.log': (False,None),
                        'primitive-legal.log': (False,None), 'dff-corrupt.log': (True,9265)}
    for key in ['word', 'word/initial', 'domains']:
        proof = read(net/key/'proof.json')
        assert proof['mapping'] == sha(net/'cec/proof.json') and proof['capture'] == cec['capture_sha256']
        if source:
            for f, h in proof['evidence'].items():
                assert sha(net/key/f) == h, (key, f)
        if key == 'word':
            assert proof['result'] == 'UNSATISFIABLE' and sum(proof['counts'].values()) == 10704
            assert proof['counts']['pin'] == proof['counts']['x_boundary'] == 698
            assert [k for k, _, _ in proof['witnesses']] == ['active','restart','idle']
            if source:
                assert re.search('^UNSATISFIABLE ', (net/key/'proof.log').read_text(), re.M)
        if key == 'word/initial':
            assert sum(proof['counts'].values()) == 9341
            assert proof['gates_arbitrary'] == 3086 and proof['gate_async_reset'] == 2
            if source:
                assert 'SAT proof finished - no model found: SUCCESS!' in (net/key/'proof.log').read_text()
        if key == 'domains':
            assert proof['proof'] == 'abc pdr' and proof['depth'] == 32
            assert proof['assertions'] == 12 and proof['assumptions'] == 1
            assert len({k for k, _ in proof['covers']}) == len(proof['covers']) == 10
            assert max(int(s) for _, s in proof['covers']) <= proof['depth']
    return bridge['synthesis_netlist_sha256'], p['optimized']['netlist_sha256']


def capture(net, public_rtl, edge_rtl, synth, routed):
    mapped, final = compare(net)
    assert sha(synth/'test/gate_level_netlist.v') == mapped
    assert sha(routed/'test/gate_level_netlist.v') == final
    events = edges(edge_rtl, True)
    assert events == edges(synth, False) == edges(routed, False)
    tests = {k: public(p) for k, p in zip(('rtl', 'mapped', 'routed'), (public_rtl, synth, routed))}
    assert tests['rtl']['duration_ns'] == tests['mapped']['duration_ns'] == tests['routed']['duration_ns']
    return dict(mapped=mapped, final=final, tests=tests, edges=events,
                proof={str(f.relative_to(net)): sha(f) for f in
                       [net/'physical.json', net/'capture/replay.json', net/'capture/cells/model.json',
                        *(net/p/'proof.json' for p in ('cec','domains','word','word/initial'))]})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--capture', type=Path, nargs=5, metavar=('NET', 'RTL', 'EDGES', 'MAPPED', 'ROUTED'))
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    if args.capture:
        assert args.output
        record = capture(*args.capture)
        with args.output.open('x') as f:
            json.dump(record, f, indent=2)
            f.write('\n')
    else:
        assert args.output is None
        record = read(ARCHIVE/'netlist/gates.json')
        mapped, final = compare(ARCHIVE/'netlist', source=False)
        assert mapped == record['mapped'] and final == record['final']
        assert final == read(ARCHIVE/'physical/selected/layout.json')['views']['nl']
        assert len(record['proof']) == 7
        for f, h in record['proof'].items():
            assert sha(ARCHIVE/'netlist'/f) == h
    for k, r in record['tests'].items():
        assert list(r['duration_ns']) == COMMON+QUAD and min(r['duration_ns'].values()) > 0
        assert r['duration_ns'] == record['tests']['rtl']['duration_ns']
        assert r['seed'] == (100403 if k == 'rtl' else 100402)
    assert set(record['tests']) == {'rtl','mapped','routed'}
    assert len(record['edges']['pad']['events']) == 16
    assert len(record['edges']['table']['events']) == 48
    assert 'UO=c1 tick=12136' in record['edges']['mail']['verdict']
    print('PASS word, initial, domains, CEC and four-state bindings, 3 x 11 tests, 64 tick records')


if __name__ == '__main__':
    if not __debug__:
        sys.exit('Enable assertions.')
    main()
