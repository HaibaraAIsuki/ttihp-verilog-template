# SPDX-License-Identifier: Apache-2.0
"""Construct a shared-input miter of the native and Slang word networks."""
from collections import Counter, defaultdict
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
TOP = 'tt_um_haibara_ppe1_cplus'
CPU = 'soc.core[0].genblk1.cpu.'


def load(path):
    return json.loads(path.read_bytes())


def vector(lsb_first):
    return '{' + ','.join(reversed(lsb_first)) + '}'


class Cut:
    def __init__(self, path, alternate):
        m = load(path)['modules'][TOP]
        self.nets = m['netnames']
        self.names = defaultdict(list)
        self.ins, self.outs, self.rams = {}, {}, {}
        self.q, self.clock, self.reset, self.logic, self.latches = {}, {}, {}, {}, {}
        for k, n in self.nets.items():
            if not n['hide_name']:
                for j, b in enumerate(n['bits']):
                    self.names[b].append((k, j))
        for k, port in m['ports'].items():
            assert port['direction'] in ('input', 'output')
            for j, b in enumerate(port['bits']):
                bank = self.ins if port['direction'] == 'input' else self.outs
                bank['PIN', k, j] = b
        # Slang preserves a latch for the unassigned size code. With mode
        # low keep its raw EN. With mode high use arbitrary old Q at size 3.
        # Check the actual EN separately for every valuation in both modes.
        if alternate:
            base = max(b for c in m['cells'].values() for v in c['connections'].values()
                       for b in v if isinstance(b, int)) + 1
            self.mode, valid = base, base + 1
            self.logic['$size_ok'] = dict(type='$ne', hide_name=1, attributes={},
                parameters=dict(A_SIGNED='0', B_SIGNED='0', A_WIDTH='10', B_WIDTH='10', Y_WIDTH='1'),
                port_directions=dict(A='input', B='input', Y='output'),
                connections=dict(A=self.bits(CPU+'mem_wordsize'), B=['1', '1'], Y=[valid]))
        for k, c in m['cells'].items():
            t, con, par = c['type'], c['connections'], c['parameters']
            if t.startswith('RM_'):
                self.rams[k] = t
                for name, bits in con.items():
                    for j, b in enumerate(bits):
                        bank = self.ins if name == 'A_DOUT' else self.outs
                        bank[k, name, j] = b
            elif t in ('$dff', '$adff', '$aldff'):
                assert con['CLK'] == m['ports']['clk']['bits']
                if t == '$adff':
                    assert not alternate and int(par['ARST_POLARITY']+par['ARST_VALUE'], 2) == 0
                if t == '$aldff':
                    assert alternate and con['AD'] == ['0', '0'] and not int(par['ALOAD_POLARITY'], 2)
                for b, d in zip(con['Q'], con['D'], strict=True):
                    assert self.names[b] and b not in self.q
                    self.q[b] = d
                    self.clock[b] = int(par['CLK_POLARITY'], 2)
                    if t != '$dff':
                        self.reset[b], = con['ARST' if t == '$adff' else 'ALOAD']
            elif t == '$dlatch':
                assert alternate and int(par['EN_POLARITY'], 2) == int(par['WIDTH'], 2) == 1
                b, = con['Q']
                assert b not in self.latches
                name, = [e for e in self.names[b] if e[0].startswith(CPU)]
                held = base + 2 + 2 * len(self.latches)
                self.latches[b] = (held, con['EN'][0], name)
                self.mux(k+'$select', con['EN'], [valid], self.mode, held+1)
                self.mux(k, [held], con['D'], held+1, b)
            elif t != '$scopeinfo':
                assert t.startswith('$') and not re.search(r'ff|latch|^\$mem|^\$sr$', t)
                assert k not in self.logic
                self.logic[k] = c

    def mux(self, name, a, b, sel, out):
        assert name not in self.logic
        self.logic[name] = dict(hide_name=1, type='$mux', parameters=dict(WIDTH='1'), attributes={},
            port_directions=dict(A='input', B='input', S='input', Y='output'),
            connections=dict(A=a, B=b, S=[sel], Y=[out]))

    def bits(self, name):
        return self.nets[name]['bits']

    def circuit(self, ins, outs):
        assert len(ins) == len(set(ins)) and all(type(i) == int for i in ins)
        ports = dict(data=dict(direction='input', bits=ins), value=dict(direction='output', bits=outs))
        names = {k: dict(hide_name=0, bits=v['bits'], attributes={}) for k, v in ports.items()}
        return dict(attributes={}, ports=ports, cells=self.logic, netnames=names)


def generate(net, dest):
    a = Cut(net/'capture/word.json', False)
    b = Cut(dest/'word.json', True)
    assert a.ins.keys() == b.ins.keys() and a.outs.keys() == b.outs.keys()
    assert len(a.rams) == 6 and a.rams == b.rams
    assert [len(k) for k in (a.ins, a.outs, a.q, b.q, a.reset, b.reset, a.latches, b.latches)] == [
        147, 698, 3345, 3119, 2, 2, 0, 68]
    assert {z for _, _, z in b.latches.values()} == {
        (CPU+n, j) for n, size in [('mem_la_wdata', 32), ('mem_la_wstrb', 4),
                                  ('mem_rdata_word', 32)] for j in range(size)}
    table = {label: q for q in a.q for label in a.names[q]}
    pair = {}
    for q in b.q:
        k, = {table[label] for label in b.names[q] if label in table}
        assert k not in pair and a.clock[k] == b.clock[q]
        pair[k] = q
    assert Counter(b.clock.values()) == {1: 3095, 0: 24}
    assert set(b.reset) == {pair[k] for k in a.reset}
    unused = load(net/'word/terms.json')['unused']
    dropped = set(a.q) - set(pair)
    assert len(dropped) == 226
    assert all([list(t) for t in a.names[q]] in unused for q in dropped)
    ai = [a.ins[k] for k in sorted(a.ins)] + sorted(a.q)
    bi = [b.ins[k] for k in sorted(a.ins)] + [pair[k] for k in sorted(pair)]
    bi += [h[0] for h in b.latches.values()] + [b.mode]
    ao = [a.outs[k] for k in sorted(a.outs)] + [a.q[k] for k in sorted(pair)]
    bo = [b.outs[k] for k in sorted(a.outs)] + [b.q[pair[k]] for k in sorted(pair)]
    ao += [a.reset[k] for k in sorted(a.reset)] + a.bits(CPU+'resetn')
    bo += [b.reset[pair[k]] for k in sorted(a.reset)] + b.bits(CPU+'resetn')
    assert len(ao) == len(bo) == 3820
    bo += [h[1] for h in b.latches.values()]
    labels = sorted(a.outs) + [a.names[q] for q in sorted(pair)]
    labels += [a.names[q] for q in sorted(a.reset)] + ['resetn'] + [v[2] for v in b.latches.values()]
    assert len(labels) == len(bo) == 3888 and labels[0] == ('PIN', 'uio_oe', 0)
    (dest/'names.json').write_text(json.dumps(labels))
    mods = dict(native=a.circuit(ai, ao), alternative=b.circuit(bi, bo))
    (dest/'operators.json').write_text(json.dumps(dict(modules=mods)))
    ids = list(range(len(a.ins))) + [ai.index(q) for q in sorted(pair)]
    args = [f'data[{i}]' for i in ids] + [f'held[{i}]' for i in range(68)] + ['mode']
    assert len(ai) == 3492 and len(args) == len(bi)

    def state(name):
        bits = a.bits(name)
        assert [pair[q] for q in bits] == b.bits(name)
        return vector([f'data[{ai.index(q)}]' for q in bits])

    inv = (HERE/'invariant.svh').read_text()
    signals = re.findall(r'\b(?:instr|latched|mem)_\w+\b', inv) + ['cpu_state']
    wires = []
    for k in sorted(set(signals)):
        width = len(a.bits(CPU+k))
        span = {1: '', 2: '[1:0] ', 8: '[7:0] '}[width]
        wires.append(f'wire {span}{k} = {state(CPU+k)};')
    text = f"""module compare(input [3491:0] data, input [67:0] held, input mode,
               output [3887:0] diff, output eligible, output released, output bad);
wire [3819:0] rd, rx;
wire [3887:0] sd, sx;
native a(.data(data),.value_d(rd),.value_x(rx));
alternative b(.data({vector(args)}),.value_d(sd),.value_x(sx));
{chr(10).join(wires)}
{inv}
wire [1:0] release_pipe = {state('release_pipe')};
assign released = release_pipe[1] && !{state('restart')} && {state('soc.go')};
assign eligible = !released || decode_safe;
assign diff[3818:0] = (rx[3818:0] ^ sx[3818:0]) |
                     (~rx[3818:0] & (rd[3818:0] ^ sd[3818:0]));
assign diff[3819] = rx[3819] || sx[3819] || (rd[3819] != released) || (sd[3819] != released);
assign diff[3887:3820] = (sx[3887:3820] ^ {{68{{!valid_width}}}}) |
                        ({{68{{valid_width}}}} & ~sd[3887:3820]);
assign bad = (eligible && (|diff[3818:0])) || (|diff[3887:3819]);
endmodule
"""
    (dest/'compare.v').write_text(text)
    return dict(input_bits=len(a.ins), compare_bits=len(ao)-1, posedge=3095, negedge=24,
                asynchronous=2, boundary=len(a.outs), omitted=len(dropped), latches=len(b.latches),
                macros=a.rams)
