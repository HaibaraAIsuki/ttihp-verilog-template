#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check the inductive cut for an arbitrary number of four-lane SPI READ groups."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import runpy
BUILD = runpy.run_path(str(HERE/"build.py"))
CASES, START, digest, make, replace = (BUILD[k] for k in ("CASES","START","digest","make","replace"))

NEGATIVE = {'lost_word','short_tail'}


def run(path, log, *cmd):
    with (path/log).open('wb') as stream:
        subprocess.run(cmd, cwd=path, stdout=stream, stderr=subprocess.STDOUT, check=True)


def simulation(path, cfg, addr, watch):
    body = (path/'quad.sv').read_text()
    body = replace(body, 'always @($global_clock) clk<=!clk;', 'always #5 clk=!clk;')
    body = replace(body, '(* anyseq *) reg [3:0] feedback;', 'wire [3:0] feedback=0;')
    body = replace(body, '(* anyconst *) reg [7:0] watch;', f"wire [7:0] watch=8'd{watch};")
    body = replace(body, '(* anyconst *) reg [27:0] addresses;', f"wire [27:0] addresses=28'h{addr:07x};")
    body = replace(body, 'if(!drive || data!=(expected[7-b]^',
                    'if(drive!==1 || data!==(expected[7-b]^')
    old = '''always @* begin
   // Only query this assertion at 2*FINISH. The bound itself is checked.
   assert(tick==FINISH && !clk && invariant && !control_error && !wrong && !missing);'''
    new = '''always @(negedge clk) if(tick==FINISH) begin
   $display("END %d %h %h %b %b %b %b %b %b %b",tick,addresses,watch,control_error,
          wrong,missing,invariant,at_boundary,image_ok,router_ok && soc_ok && group_ok);
   $finish;'''
    (path/'replay.sv').write_text(replace(body,old,new))
    run(path,'compile.log','iverilog','-g2012','-DPPE_PORTABLE_RAM','-s','quad',
        'ppe_sample_filter.v','ppe_engine.v','router.v','mac.v','stream.v','replay.sv','-o','replay.vvp')
    run(path,'simulation.log','vvp','-N','replay.vvp')
    line, = (s for s in (path/'simulation.log').read_text().splitlines() if s.startswith('END '))
    _,tick,data,byte,control,wrong,missing,boundary,ready,rom,rest = line.split()
    assert int(tick) == cfg['finish'] and int(data,16) == addr and int(byte,16) == watch
    assert control == '0' and wrong == missing == '0000' and rest == '1', line
    kind = cfg['case']
    assert boundary == ('0' if kind in NEGATIVE else '1'), line
    assert ready == ('0000' if kind == 'short_tail' else '1111'), line
    assert rom == ('0000' if kind == 'lost_word' else '1111'), line
    return dict(engine=ready, memory=rom, wrong=wrong, missing=missing, invariant=boundary)


def symbols(model):
    result = {}
    states = re.findall(r'^(\d+) state ', model, re.M)
    for key, width in [('addresses',28), ('watch',8)]:
        (s,v), = re.findall(fr'^\d+ uext (\d+) (\d+) 0 {key} ;',model,re.M)
        assert f'\n{s} sort bitvec {width}\n' in model and f'\n{v} state {s}\n' in model
        assert re.search(fr'^\d+ next {s} {v} {v}$', model, re.M)
        assert not re.search(fr'^\d+ init {s} {v} ', model, re.M)
        result[key] = (states.index(v),width)
    return result


def check(name, path, review):
    if not review:
        make(path,name)
        run(path,'out.log','yosys','-Q','-ql','build.log','model.ys')
    cfg = json.loads((path/'setup.json').read_text())
    k = cfg['half_step']
    assert cfg['case'] == name and k == 2*cfg['cycles']
    assert cfg['initial_tick'] == (START if cfg['step'] else 0)
    assert cfg['finish'] == cfg['initial_tick']+k//2
    if not review:
        run(path,'btor.log','btormc','-v','-kmin',str(k),'-kmax',str(k),'quad.btor')
    with tempfile.TemporaryDirectory() as tmp:
        dest = Path(tmp)/'model'
        make(dest,name)
        assert cfg == json.loads((dest/'setup.json').read_text())
        for f, sha in cfg['fixture'].items():
            assert digest(path/f) == sha
        run(dest,'out.log','yosys','-Q','-ql','build.log','model.ys')
        assert digest(path/'quad.btor') == digest(dest/'quad.btor')
    model = (path/'quad.btor').read_text()
    assert not re.search(r'^\d+ constraint ',model,re.M)
    assert len(re.findall(r'^\d+ bad ',model,re.M)) == 1
    ids = symbols(model)
    log = (path/'btor.log').read_text()
    assert f'calling BMC on 1 properties from bound {k} up-to maximum bound k = {k}' in log
    assert '1 bad, 0 constraints' in log
    assert f'checking forward frame bad state property 0 at bound k = {k}' in log
    result = {key:cfg[key] for key in ('case','step','burst','initial_tick','finish','cycles','half_step','fixture')}
    result['model'] = digest(path/'quad.btor')
    if cfg['burst']:
        result.update({key:cfg[key] for key in ('low','high','leads','early')})
    values = dict(addresses=0x5a0ff81, watch=19)
    if name in NEGATIVE:
        assert f'bad state property 0 reachable at bound k = {k} SATISFIABLE' in log
        witness, = re.findall(r'^sat\nb0\n.*?^\.\n',log,re.M|re.S)
        assert f'\n#{k}\n' in witness and f'\n@{k}\n' in witness
        (path/'witness.btor').write_text(witness)
        run(path,'recheck.log','btorsim','-c','quad.btor','witness.btor')
        for key, (idx,width) in ids.items():
            binary, = re.findall(fr'^{idx} ([01]+) state{idx}#0$',witness,re.M)
            assert len(binary) == width
            values[key] = int(binary,2)
        if name == 'lost_word':
            assert values['watch'] == 19
        result['verdict'] = 'counterexample'
    else:
        assert f'bad state property 0 at bound k = {k} UNSATISFIABLE' in log
        assert '\nsat\n' not in log
        result['verdict'] = 'closed' if cfg['step'] else 'established'
    result['replay'] = dict(**values,**simulation(path,cfg,values['addresses'],values['watch']))
    print('PASS', name, 'k', k, result['verdict'], flush=True)
    return cfg, result


def main():
    if not __debug__:
        sys.exit('Enable assertions')
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('output', type=Path)
    p.add_argument('--review', action='store_true',help='regenerate models, check saved logs and replay')
    p.add_argument('--jobs', type=int, choices=[1,2,3], default=1)
    a = p.parse_args()
    out = a.output.resolve()
    out.mkdir(parents=True, exist_ok=a.review)
    with ThreadPoolExecutor(a.jobs) as pool:
        results = list(pool.map(lambda k:check(k,out/k,a.review), CASES))
    start = results[0][0]
    for cfg, result in results:
        assert cfg['source'] == start['source'] and cfg['contract'] == start['contract']
        for data in ('routes.hex','words.hex','reply.hex'):
            assert cfg['fixture'][data] == start['fixture'][data]
    src = start['source'] | {'verification/service/run.py':digest(HERE/'run.py')}
    versions = {}
    for cmd in (['yosys','-V'], ['btormc','--version'], ['iverilog','-V']):
        versions[cmd[0]] = subprocess.check_output(cmd, text=True, stderr=subprocess.STDOUT).splitlines()[0]
    summary = dict(source=src, versions=versions, contract=start['contract'], cases=[r for c,r in results])
    (out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')


if __name__ == '__main__':
    main()
