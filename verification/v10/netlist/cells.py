#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check binary cell functions against Yosys and IHP executable models.

Every FF is initialized by a real edge first. Exercise every binary tuple of
old Q, previous clock, next clock, D, reset and enable. Check asynchronous
reset before the transition, enable/reset priority, both edges and no edge.
No timing violation or unknown-state behavior is implied by these tests.
"""
from collections import Counter
from pathlib import Path
import json
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mapping import DFF, digest, ff_function, load, primitive, rows


def instance(kind, index, spec):
    params = ', '.join(f'.{port}({signal})' for port,signal in spec.items())
    return f'\\{kind}  u{index} ({params});'


def test_ff(kind, index, pins, wires, body):
    mapped = kind in DFF
    assert set(pins) <= {'D','CLK','RESET_B','Q'} if mapped else set(pins) <= set('CDEQR')
    clk = 'CLK' if mapped else 'C'
    controls = sorted(set(pins)-{clk,'Q'})
    tag = f'q{index}'
    wires.append(f'wire {tag};')
    spec = {k:k for k in pins}
    spec['Q'] = tag
    wires.append(instance(kind, index, spec))
    n = 0
    def check(q, test):
        body.append(f'#4; if ({tag} !== 1\'b{q}) $fatal(1, "{kind} vector {n} {test}");')
    for old, start, stop in rows(3):
        # Find a normal capture edge on this FF. Initialization itself is
        # checked, so a wrong choice of reset/enable cannot mask a mistake.
        init = None
        inactive = ff_function(kind,dict.fromkeys(pins,0))[0]
        active = 1-inactive
        for pattern in rows(len(controls)):
            d = dict(zip(controls,pattern))
            if d['D'] != old:
                continue
            if all(ff_function(kind,dict(d, Q=q, D=x, **{clk:active})) == (1,1,x)
                   for x,q in rows(2)):
                init = d
                break
        assert init is not None
        def assign(d):
            return ' '.join(f'{p}={v};' for p,v in d.items())
        for pattern in rows(len(controls)):
            drive = dict(zip(controls,pattern))
            body.append(f'{clk}={inactive}; {assign(init)} #4; {clk}={active};')
            check(old, 'init')
            body.append(f'{clk}={start}; #4; {assign(drive)}')
            pre, rb, _ = ff_function(kind,dict(drive,Q=old, **{clk:start}))
            prev = old if rb else 0
            check(prev, 'async')
            cur, rb, data = ff_function(kind,dict(drive,Q=prev, **{clk:stop}))
            body.append(f'{clk}={stop};')
            check(0 if not rb else data if not pre and cur else prev, 'transition')
            n += 1
    return n


def run(snapshots, libs, out):
    out.mkdir()
    libraries = libs/'sg13cmos5l_stdcell/verilog'
    models = [libraries/f'sg13cmos5l_{s}.v' for s in ('udp','stdcell')]
    simcells = Path(subprocess.check_output(['yosys-config','--datdir'],text=True).strip())/'simcells.v'
    ports = {}
    for stage in ['primitive','legal','dff']:
        for c in load(snapshots/(stage+'.json'))['cells'].values():
            kind = c['type']
            if not (kind.startswith('$_') or kind in DFF):
                continue
            pins = sorted(c['connections'])
            assert pins == ports.setdefault(kind,pins)
    for kind in DFF:
        assert ports.setdefault(kind,['CLK','D','Q','RESET_B']) == ['CLK','D','Q','RESET_B']
    wires = ['`timescale 1ns/1ps','module cells;', 'reg CLK, RESET_B, A, B, C, R, S, D, E;']
    body = ['initial begin']
    counts = Counter()
    for i, (kind,p) in enumerate(sorted(ports.items())):
        if 'Q' in p:
            counts[kind] = test_ff(kind,i,p,wires,body)
            continue
        tag = f'y{i}'
        wires.append(f'wire {tag};')
        ps = [k for k in p if k!='Y']
        wires.append(instance(kind,i,dict({k:k for k in ps},Y=tag)))
        for r in rows(len(ps)):
            d = dict(zip(ps,r))
            expect = primitive(kind,d)
            body.append(' '.join(f'{k}={v};' for k,v in d.items())+
                        f' #4; if ({tag} !== 1\'b{expect}) $fatal(1, "{kind} {r}");')
            counts[kind] += 1
    tb = out/'cells.sv'
    tb.write_text('\n'.join(wires+body+['$display("PASS");','end','endmodule','']))
    subprocess.run(['iverilog','-g2012','-DSIM','-DGL_TEST','-DFUNCTIONAL','-s','cells',
                    '-o','cells.vvp','cells.sv',simcells,*models],cwd=out,check=True)
    result = subprocess.check_output(['vvp','-N','cells.vvp'],cwd=out,text=True)
    assert result.strip()=='PASS',result
    record = dict(vectors=counts, total=sum(counts.values()), testbench=digest(tb),
                  models={f.name:digest(f) for f in [simcells,*models]})
    (out/'model.json').write_text(json.dumps(record,sort_keys=True,indent=2)+'\n')
    print('PASS',len(counts),'cell types',sum(counts.values()),'binary cases')


if __name__=='__main__':
    assert __debug__
    run(*(Path(x).resolve() for x in sys.argv[1:]))
