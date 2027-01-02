#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Vary individual bit periods from nine to ten reference clocks on all four lanes."""
import argparse
import json
from pathlib import Path
import re
import runpy
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
C = runpy.run_path(str(HERE/'run.py'))
ROOT, run, digest = (C[k] for k in ('ROOT','run','digest'))
replace = C['BUILD']['replace']
ARCHIVE = C['ARCHIVE'].with_name('period.json')
SEED = 76042


def make(d, early, mixed=False):
    cfg=C['make'](d,early)
    path=d/'quad.sv'
    s=path.read_text()
    s=replace(s,'localparam PERIOD=10, LEAD=16, HOLD=6;', 'localparam LEAD=16, HOLD=6;')
    s=replace(s,'localparam ORIGIN=START+LEAD, STATUS=ORIGIN+8*PERIOD, READ=ORIGIN+24*PERIOD;',
              'localparam ORIGIN=START+LEAD;')
    # Absolute time oracle formed from the prefix sums of the packet choices.
    # The peer uses only its running phase counter and its current low duration.
    s=replace(s,'wire [11:0] last=ORIGIN+n*PERIOD;', '''wire [11:0] slot [0:32];
   assign slot[0]=ORIGIN;
   for(genvar j=0;j<32;j=j+1) begin: calendar
       assign slot[j+1]=slot[j]+9+late[j];
   end
   wire [11:0] last=slot[n];''')
    s=replace(s,'if(phase==9)', 'if(phase==low_len+3)')
    s=s.replace('ORIGIN+index*PERIOD','slot[index]')
    for word,i in [('STATUS',8),('READ',24)]:
        s=s.replace(word+'+8*PERIOD',f'slot[{i+8}]')
        s=s.replace(word+'+b*PERIOD',f'slot[{i}+b]')
        s=s.replace('tick<='+word,f'tick<=slot[{i}]')
    assert 'PERIOD' not in s
    if mixed:
        # Choose the period first. A nine-clock bit is always 5/4.
        # On any ten-clock bit the rising-edge choice is independent.
        s=replace(s,'reg [279:0] packets;', 'reg [407:0] packets;')
        s=replace(s,'wire [31:0] late=packets[152+i*32+:32];','''wire [31:0] extra=packets[280+i*32+:32];
   wire [31:0] late=packets[152+i*32+:32] & extra;''')
        s=replace(s,'slot[j]+9+late[j]', 'slot[j]+9+extra[j]')
        s=replace(s,'if(phase==low_len+3)', 'if(phase==8+extra[index[4:0]])')
        cfg.update(mixed=True,packet_bits=408,period_choices=128)
    path.write_text(s)
    cfg.update(variable=True)
    cfg['source'][str(Path(__file__).resolve().relative_to(ROOT))]=digest(Path(__file__))
    cfg['fixture']['quad.sv']=digest(path)
    (d/'setup.json').write_text(json.dumps(cfg,indent=2)+'\n')
    return cfg


def packet(j, mixed):
    raw=C['example'](j*0x55555555)
    if mixed:
        for lane in range(4):
            pattern=0x99999999^(j*0x33333333)^(lane*0x55555555)
            if lane==2:
                pattern=(pattern&~(1<<24))|((j!=0)<<24)
            raw |= pattern<<(280+32*lane)
    return raw


def offset(raw, mixed):
    # Twenty-four completed slots precede the first payload bit.
    start=344 if mixed else 216
    return 16+24*9+4+((raw>>start)&0xffffff).bit_count()


def simulate(d, cfg, j):
    mixed=cfg.get('mixed',False)
    raw=packet(j,mixed)
    # Lane 2 of these test packets always supplies a valid 32-bit READ.
    assert (raw>>108)&63==32 and (raw>>91)&0x1ffff==0x600
    low6=(raw>>240)&1 and (not mixed or (raw>>368)&1)
    wrong=cfg['early'] and not low6
    obs=C['replay'](d,cfg,raw,wrong)
    if wrong:
        error,=re.findall(r'^FAIL lane\s+(\d+) tick\s+(\d+) n', (d/'sim.log').read_text(),re.M)
        sample=offset(raw,mixed)
        assert (int(error[0]),int(error[1])-cfg['initial_tick']-1)==(2,sample)
        obs['offset']=sample
    return obs


def build(d, early, mixed):
    cfg=make(d,early,mixed)
    run(d,'out.log','yosys','-Q','-ql','build.log','model.ys')
    model=d/'quad.btor'
    text=model.read_text()
    C['CMD']['audit'](text,True)
    C['witness'](text,None,cfg)
    return cfg,text


def models(d, early, mixed):
    cfg,text=build(d,early,mixed)
    simulations=[]
    checks=[]
    for i in range(4):
        simulations.append(simulate(d,cfg,i))
        expected=early and i in (0,2)
        tr=C['TERMINAL']['concrete'](text,packet(i,mixed),SEED+i)
        checks.append(C['TERMINAL']['verify'](text,tr,expected))
    print('PASS four SPI replays, four btorsim terminal tests and four converse controls',
          d.name,flush=True)
    decision=C['decide'](d/'quad.btor',early)
    print(decision,flush=True)
    return dict(model=digest(d/'quad.btor'),setup=cfg,decision=decision,
                simulations=simulations,terminal=checks)


def inputs(early,mixed):
    cfg=C['fixtures'](early)
    with tempfile.TemporaryDirectory() as temp:
        modified=make(Path(temp)/'period',early,mixed)
    assert modified['contract']==cfg['contract'] and modified['variable']
    assert cfg['half_step']==modified['half_step']==712 and modified['packet_bits']==(408 if mixed else 280)
    assert cfg['edge_choices']==modified['edge_choices']==128
    if mixed:
        assert modified['mixed'] and modified['period_choices']==128
    modified['source'].update(cfg['source'])
    return modified


def check(data, replay, symbolic, mixed):
    assert data['seed']==SEED and set(data['cases'])==set(C['NAMES'])
    for i,name in enumerate(C['NAMES']):
        early=bool(i)
        rec=data['cases'][name]
        assert re.fullmatch('[0-9a-f]{64}',rec['model'])
        assert rec['setup']==inputs(early,mixed)
        assert rec['decision']=='PASS bound 712 bad == '+('early_READ2' if i else 'false')
        assert len(rec['terminal'])==len(rec['simulations'])==4
        for j,(obs,t) in enumerate(zip(rec['simulations'],rec['terminal'],strict=True)):
            assert int(obs['packet'],16)==packet(j,mixed)
            wrong=early and j in (0,2)
            assert obs['wrong']==('0100' if wrong else '0000')
            assert obs['ready']=='1' and obs['engine']=='1111' and obs['missing']=='0000'
            assert [lane['response'] for lane in obs['lanes']]==[8,8,8,0]
            if mixed:
                for k,lane in enumerate(obs['lanes']):
                    n=lane['length']
                    mask=(1<<n)-1
                    long=(packet(j,mixed)>>(280+32*k))&mask
                    late=(packet(j,mixed)>>(152+32*k))&long
                    assert lane['low6']==late.bit_count()
                    assert lane['low5_high4']==n-long.bit_count()
                    assert lane['low5_high5']==long.bit_count()-late.bit_count()
                    assert lane['low5']==lane['low5_high5']+lane['low5_high4']
            assert t['frame']==712 and t['bad']==wrong and t['converse_rejected']
            assert re.fullmatch('[0-9a-f]{64}',t['trace'])
            if early:
                orig=data['cases']['edges']['simulations'][j]
                for key in ('packet','pins_sha256','lanes'):
                    assert obs[key]==orig[key]
                if wrong:
                    assert obs['offset']==offset(packet(j,mixed),mixed)
        if not (replay or symbolic):
            continue
        with tempfile.TemporaryDirectory() as temp:
            d=Path(temp)/name
            cfg,text=build(d,early,mixed)
            assert digest(d/'quad.btor')==rec['model']
            if replay:
                for j in range(4):
                    assert simulate(d,cfg,j)==rec['simulations'][j]
                    tr=C['TERMINAL']['concrete'](text,packet(j,mixed),SEED+j)
                    assert rec['terminal'][j]==C['TERMINAL']['verify'](text,tr,early and j in (0,2))
            if symbolic:
                assert C['decide'](d/'quad.btor',early)==rec['decision']
    print('PASS 128 independent slots, early controls and', '5/4, 5/5, 6/4' if mixed else '5/4, 6/4')


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('output',nargs='?',type=Path,help='generate a new proof in a fresh directory')
    ap.add_argument('--replay',action='store_true',help='replay the eight btorsim and Icarus traces')
    ap.add_argument('--symbolic',action='store_true',help='recheck both decision diagram results')
    ap.add_argument('--mixed',action='store_true',help='also allow 5/5 on any ten-clock bit')
    args=ap.parse_args()
    mixed=args.mixed
    archive=ARCHIVE.with_name('mixed.json') if mixed else ARCHIVE
    if not args.output:
        check(json.loads(archive.read_text()),args.replay,args.symbolic,mixed)
        return
    cases={}
    for i,name in enumerate(C['NAMES']):
        cases[name]=models(args.output/name,bool(i),mixed)
        cases[name]['setup']['source'].update(C['fixtures'](bool(i))['source'])
    versions={}
    for cmd in (['yosys','-V'],['iverilog','-V'],['c++','--version']):
        versions[cmd[0]]=subprocess.check_output(cmd,stderr=subprocess.STDOUT,text=True).splitlines()[0]
    data=dict(cases=cases,versions=versions,seed=SEED)
    check(data,False,False,mixed)
    (args.output/'summary.json').write_text(json.dumps(data,indent=2)+'\n')


if __name__=='__main__':
    if not __debug__:
        sys.exit('Enable assertions.')
    main()
