#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Independently prove pin and idle deadlines with PDR, omitting the inductive hints."""
import argparse
import json
from pathlib import Path
import re
import runpy
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
BASE = runpy.run_path(str(HERE.parent/'commands/build.py'))
ROOT, replace, digest = (BASE[key] for key in ('ROOT', 'replace', 'digest'))
ARCHIVE = ROOT/'evidence/v10/recovery/direct.json'
PROPERTIES = 8
PDR = '''[options]
mode prove
multiclock on

[engines]
abc pdr -r

[script]
read_verilog -sv -D PPE_PORTABLE_RAM ppe_sample_filter.v ppe_engine.v router.v mac.v stream.v
read_verilog -formal -sv quad.sv
prep -top quad -flatten
memory -nordff
opt -full

[files]
ppe_engine.v
ppe_sample_filter.v
mac.v
stream.v
router.v
quad.sv
reply.hex
words.hex
'''
OBSERVER = '''
 // Only the previous pad states, raw selects and idle input history are stored.
 reg [3:0] past1=15, past2=15, past3=15, past4=15, past5=15;
 reg [3:0] prior_oe=0, prior_d=0;
 reg [13:0] quiet_samples=0;
 always @(posedge clk) begin
    past1 <= {pins[9],pins[6],pins[3],pins[0]};
    past2 <= past1;
    past3 <= past2;
    past4 <= past3;
    past5 <= past4;
    prior_oe <= oe[7:4];
    prior_d <= dout[7:4];
    quiet_samples <= {quiet_samples[12:0], pins == 12'h249};
    assert(active==15 && fault==0 && done==0);
    assert(!deny && !group_error && soc_ok && group_ok && armed==0);
    assert(writing==0 && &image_ok && publish==0 && snapshot==0);
    assert(leased && !stream_mode && !quiet && oe[3:0]==0 && remapped_uo==0);
    assert((prior_oe & ~oe[7:4] & (prior_d^dout[7:4]))==0);
    assert((oe[7:4] & past4)==0);
    assert((dout[7:4] & past4 & past5)==0);
    if (&quiet_samples) assert(invariant);
 end
'''


def make(folder):
    setup = BASE['make'](folder,5,None)
    path = folder/'quad.sv'
    text = path.read_text()
    text = text[:text.index('// Four independent')] + text[text.index(' wire invariant ='):]
    text = text[:text.index(' reg control_error=')] + OBSERVER + text[text.index('endmodule'):]
    text = replace(text, ' wire [11:0] pins;', ' (* anyseq *) reg [11:0] pins;')
    text = replace(text, f" reg [11:0] tick={setup['initial_tick']};", '')
    text = replace(text,' always @(posedge clk) tick<=tick+1;', '')
    text = replace(text,'live=tick>=2', "live=1'b1")
    assert 'tick' not in text and 'packets' not in text and text.count('assert(')==PROPERTIES
    assert 'wire [31:0] a=0,d=0;' in text
    path.write_text(text)
    (folder/'model.ys').unlink()
    (folder/'setup.json').unlink()
    (folder/'direct.sby').write_text(PDR)
    fixtures = {p.name:digest(p) for p in sorted(folder.iterdir())}
    assert set(fixtures) == (set(setup['fixture']) - {'model.ys'}) | {'direct.sby'}
    for k in fixtures.keys()-{'quad.sv','direct.sby'}:
        assert fixtures[k] == setup['fixture'][k]
    source = setup['source'] | {str(Path(__file__).resolve().relative_to(ROOT)):digest(Path(__file__))}
    return dict(source=source, contract=setup['contract'], fixture=fixtures)


def extract(folder):
    with tempfile.TemporaryDirectory() as temp:
        r = make(Path(temp)/'model')
    work = folder/'direct'
    for k,h in r['fixture'].items():
        assert digest(folder/k)==h
        if k not in ('direct.sby','routes.hex'):
            assert digest(work/'src'/k)==h
    log = (work/'logfile.txt').read_text()
    assert (work/'status').read_text().split()[0]=='PASS' and 'DONE (PASS, rc=0)' in log
    assert 'Property proved.' in log and 'engine_0 (abc pdr -r) returned PASS' in log
    aiger = work/'model/design_aiger.aig'
    mapping = work/'model/design_aiger.ywa'
    head = aiger.read_bytes().split(b'\n',1)[0].decode().split()
    assert head[0]=='aig' and list(map(int,head[6:]))==[PROPERTIES,0,0,0]
    m = json.loads(mapping.read_bytes())
    assert not (m['inputs'] or m['assumes'] or m['lives'])
    assert len(m['asserts']) == PROPERTIES
    assert len(m['seqs'])==12 and all(k['path']==['\\pins'] for k in m['seqs'])
    assert sorted(k['offset'] for k in m['seqs']) == list(range(12))
    frames = {int(i):int(j) for i,j in re.findall(r'Proved output (\d+) in frame (\d+)', log)}
    assert set(frames) == set(range(PROPERTIES))
    r.update(method='ABC PDR', status='PASS', unconstrained_pins=12,
             frames=[frames[n] for n in range(PROPERTIES)], model=digest(aiger), mapping=digest(mapping),
             log=digest(work/'logfile.txt'), yosys=subprocess.check_output(['yosys','-V'],text=True).strip(),
             sby=subprocess.check_output(['sby','--version'],text=True).strip())
    return r


def check(r):
    with tempfile.TemporaryDirectory() as temp:
        for k,v in make(Path(temp)/'model').items():
            assert r[k]==v
    assert r['method']=='ABC PDR' and r['status']=='PASS' and r['unconstrained_pins']==12
    assert len(r['frames'])==PROPERTIES and min(r['frames'])>=0
    assert all(re.fullmatch('[0-9a-f]{64}',r[k]) for k in ('mapping','model','log'))
    regular = json.loads((ARCHIVE.parent/'summary.json').read_bytes())
    assert r['contract']==regular['setup']['contract']
    print('PASS independent recovery record, eight PDR properties and no peer assumptions')


if __name__=='__main__':
    if not __debug__:
        sys.exit('Enable assertions.')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('path', nargs='?', type=Path)
    parser.add_argument('--review', action='store_true')
    a = parser.parse_args()
    if a.path:
        if not a.review:
            make(a.path)
            subprocess.run(['sby','-f','direct.sby'],cwd=a.path,check=True)
        result = extract(a.path)
        (a.path/'summary.json').write_text(json.dumps(result,indent=2)+'\n')
        if (ARCHIVE.parent/'summary.json').exists():
            check(result)
    else:
        check(json.loads(ARCHIVE.read_bytes()))
