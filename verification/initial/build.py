# SPDX-License-Identifier: Apache-2.0
"""Compile a checked routed netlist into a conservative set-valued machine."""
from collections import Counter
from functools import cache
from itertools import product
import json
from pathlib import Path
import re
import runpy

HERE = Path(__file__).resolve().parent
EQ = runpy.run_path(str(HERE.parent/'v10/netlist/equiv4.py'))


def lift(table):
    """Form the smallest output set for each independent tuple of input sets."""
    n = len(table['inputs'])
    assert n <= 5
    lookup = dict(zip(EQ['vectors'](n), table['values'], strict=True))
    binary = {v: int(y) for v, y in lookup.items() if set(v) <= {'0','1'}}
    assert len(binary) == 2**n and set(binary.values()) <= {0, 1}
    values = []
    for bits in product(('0', '1', '01'), repeat=n):
        results = {binary[''.join(w)] for w in product(*bits)}
        values.append(str(next(iter(results))) if len(results) == 1 else '2')
    return ''.join(values)


def compile_plan(source, proof, out):
    types = {}
    meta, states, drivers, ends = EQ['build'](source,types)
    models = json.loads(proof.read_text())
    assert models['optimized'] == meta
    assert models['identical_observations'] == 9962
    tables = models['characterization']['tables']
    # The comparison may include extra cells seen only at the floorplan.
    assert all(types[k] == {field:tables[k][field] for field in spec}
               for k,spec in types.items())
    order = sorted(types)
    lut = {key:lift(tables[key]) for key in order}
    sources = {(v[1],v[2]):net for net,v in drivers.items() if v[0]=='source'}
    assert len(sources)==3235
    names = list(sources.values())
    index = {name:i for i,name in enumerate(names)}
    ops = []
    busy = set()
    clocks = {'clk'}

    def assign(net):
        if net in index:
            return index[net]
        assert net not in busy, net
        busy.add(net)
        kind, ins = drivers[net]
        args = [assign(n) for n in ins]
        if clocks.intersection(ins):
            assert len(ins)==1 and lut[kind] in ('012','102')
            clocks.add(net)
        index[net] = len(names)
        names.append(net)
        ops.append((order.index(kind), *args))
        busy.remove(net)
        return index[net]

    for name in drivers:
        assign(name)
    assert len(index)==len(drivers) and len(ops)==meta['combinational_instances']
    assert all((n in clocks)==(p in ('CLK','A_CLK')) for (k,p),n in ends.items())

    @cache
    def origin(net):
        spec=drivers[net]
        if spec[0]=='source':
            return net,0
        kind, ins = spec
        if not ins:
            assert lut[kind] in ('0','1')
            return 'constant',int(lut[kind])
        if len(ins)==1 and lut[kind] in ('012','102'):
            root,inv=origin(ins[0])
            return root,inv^(lut[kind]=='102')
        return net,0

    sel, pins = drivers['selected']
    assert lut[sel][:2]=='00' and len(pins)==2
    assert [lut[sel][j] for j in (0,1,3,4)]==list('0001')
    assert {origin(n) for n in pins}=={('ena',0),('rst_n',0)}

    def vec(name):
        return [index[f'{name}[{i}]'] for i in range(8)]

    ports=[index[n] for n in ['clk','ena','rst_n']]+vec('ui_in')+vec('uio_in')
    ff=[]
    mem=[]
    for k,(kind,pins) in states.items():
        def net(p):
            return ends[k,p]
        if kind in EQ['DFF']:
            assert set(pins)=={'Q','D','CLK','RESET_B'}
            src, edge = origin(net('CLK'))
            reset = origin(net('RESET_B'))
            assert src=='clk' and reset in [('selected',0),('constant',1)]
            ff.append((edge, int(reset[0]=='selected'), index[sources[k,'Q']],index[net('D')]))
        else:
            depth,width=map(int,re.search(r'_(\d+)x(\d+)_',kind).groups())
            assert origin(net('A_CLK'))==('clk',0) and origin(net('A_DLY'))==('constant',1)
            for p in pins:
                if p.startswith('A_BIST_'):
                    assert origin(net(p))==('constant',0)
            def word(p,count):
                return [index[net(f'A_{p}[{i}]')] for i in range(count)]
            ab=depth.bit_length()-1
            assert 2**ab==depth
            used={'A_CLK','A_DLY','A_WEN','A_REN','A_MEN'}
            used.update(f'A_{p}[{i}]' for p in ('DOUT','DIN','BM') for i in range(width))
            used.update(f'A_ADDR[{i}]' for i in range(ab))
            assert set(p for p in pins if not p.startswith('A_BIST_'))==used
            mem.append((ab,width,index[net('A_MEN')],index[net('A_WEN')],index[net('A_REN')],
                        *word('ADDR',ab),*word('DIN',width),*word('BM',width),
                        *(index[sources[k,f'A_DOUT[{i}]']] for i in range(width))))
    assert Counter((e,r) for e,r,*_ in ff)=={(0,0):3062,(0,1):2,(1,0):24}
    assert Counter(m[:2] for m in mem)=={(8,16):4,(9,32):1,(10,32):1}
    assert set(ports+[x[2] for x in ff]+[v for m in mem for v in m[-m[1]:]])==set(range(len(sources)))
    with (out/'machine.txt').open('w') as f:
        print(len(names),len(sources),len(ops),len(order),file=f)
        print(*ports,*vec('uio_oe'),*vec('uio_out'),*vec('uo_out'),file=f)
        for kind in order:
            print(len(types[kind]['inputs']),lut[kind],file=f)
        for op in ops:
            print(*op,file=f)
        for row in ff+mem:
            print(*row,file=f)
    (out/'signals.txt').write_text('\n'.join(names)+'\n')
    return dict(netlist=meta, types=len(order), gates=len(ops),clock_nets=len(clocks),
                lifted_cases=sum(map(len,lut.values())), storage_bits=3088+128+sum((1<<m[0])*m[1] for m in mem))
