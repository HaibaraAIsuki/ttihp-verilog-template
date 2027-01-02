#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Prove the SPI command boundary for four arbitrary frames with deliberate counterexamples."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import runpy
import sys
import tempfile
import subprocess

HERE = Path(__file__).resolve().parent
BUILD = runpy.run_path(str(HERE/'build.py'))
REPLAY = runpy.run_path(str(HERE/'replay.py'))
SERVICE = REPLAY['SERVICE']
ROOT, digest, run = BUILD['ROOT'], BUILD['digest'], REPLAY['run']
CASES = {'cold':None, 'peak':(5,None), 'reserve':(6,None),
         'strict':(5,6,6,6,False,True), 'strict_reserve':(6,9,6,6,False,True),
         'early':(5,15,6,1), 'flip':(5,1,6,6,True)}
NEGATIVE = {'strict','strict_reserve','early','flip','abort13'}
SPAN = {'gap':(5,True), 'all5':(5,), 'all6':(6,), 'abort13':(5,False,True)}


def configure(path, key):
    if key in SPAN:
        return runpy.run_path(str(HERE/'span.py'))['make'](path,*SPAN[key])
    return BUILD['cold'](path) if key=='cold' else BUILD['make'](path,*CASES[key])


def audit(model, free):
    assert len(re.findall(r'^\d+ bad ',model,re.M))==1
    assert not re.search(r'^\d+ constraint ',model,re.M)
    def signal(key):
        (s,v),=re.findall(fr'^\d+ uext (\d+) (\d+) 0 {re.escape(key)} ;',model,re.M)
        return s,v
    for name,bits in [('image_ok','1111'),('writing','0000')]:
        s,v=signal(name)
        assert f'\n{s} sort bitvec 4\n' in model and f'\n{v} const {s} {bits}\n' in model
    if not free:
        return
    # clk2fflogic represents a register at the initial low phase by the
    # false arm of an edge mux. Check all eight independent starting bytes.
    nodes = {p[0]:p[1:] for p in map(str.split,model.splitlines()) if p and p[0].isdigit()}
    init = {y[2]:y[3] for y in nodes.values() if y[0]=='init'}
    def value(n):
        row=nodes[n]
        if row[0]=='state':
            return value(init[n])
        if row[0]=='const':
            return row[2]
        if row[0]=='concat':
            return value(row[2])+value(row[3])
        if row[0]=='eq':
            return str(int(value(row[2])==value(row[3])))
        raise ValueError(row)
    seen=set()
    for i in range(4):
        for word in ('x','tx'):
            s,v=signal(f'engine[{i}].genblk1.p.{word}')
            mux=nodes[v]
            assert nodes[s]==['sort','bitvec','8'] and mux[:2]==['ite',s]
            assert value(mux[2])=='0'
            state=mux[4]
            assert nodes[state]==['state',s] and state not in init
            seen.add(state)
    assert len(seen)==8


def check(out,name,review):
    path=out/name
    if not review:
        cfg=configure(path,name)
        run(path,'out.log','yosys','-Q','-ql','build.log','model.ys')
        k=cfg['half_step']
        run(path,'btor.log','btormc','-v','-kmin',str(k),'-kmax',str(k),'quad.btor')
    cfg=json.loads((path/'setup.json').read_text())
    k=cfg['half_step']
    assert k==2*cfg['cycles'] and cfg['initial_tick']+k//2==cfg['finish']
    with tempfile.TemporaryDirectory() as tmp:
        dest=Path(tmp)/'rebuild'
        assert cfg==configure(dest,name)
        for key,sha in cfg['fixture'].items():
            assert digest(path/key)==sha
        run(dest,'out.log','yosys','-Q','-ql','build.log','model.ys')
        assert digest(dest/'quad.btor')==digest(path/'quad.btor')
    model=(path/'quad.btor').read_text()
    log=(path/'btor.log').read_text()
    assert '1 bad, 0 constraints' in log
    assert f'calling BMC on 1 properties from bound {k} up-to maximum bound k = {k}' in log
    assert f'checking forward frame bad state property 0 at bound k = {k}' in log
    neg=name in NEGATIVE
    trace=None
    if neg:
        assert f'bad state property 0 reachable at bound k = {k} SATISFIABLE' in log
        trace,=re.findall(r'^sat\nb0\n.*?^\.\n',log,re.M|re.S)
        assert f'\n#{k}\n' in trace and f'\n@{k}\n' in trace
        (path/'witness.btor').write_text(trace)
        run(path,'recheck.log','btorsim','-c','quad.btor','witness.btor')
    else:
        assert f'bad state property 0 at bound k = {k} UNSATISFIABLE' in log
    if name=='cold':
        SERVICE['symbols'](model)
        sim=SERVICE['simulation'](path,cfg,0x5a0ff81,19)
    else:
        audit(model,cfg['mask'] is None)
        data=REPLAY['witness'](model,trace,cfg)
        sim=REPLAY['replay'](path,cfg,data,neg)
        if name.startswith('strict'):
            # The exact failing sequence must also succeed with the revised
            # invariant. Require full idle readiness on every physical pin.
            with tempfile.TemporaryDirectory() as temp:
                dst=Path(temp)/'relaxed'
                positive=BUILD['make'](dst,*CASES[name][:2])
                sim['corrected']=REPLAY['replay'](dst,positive,data)
        if name=='abort13':
            lane=(data>>76)&((1<<38)-1)
            assert lane>>32==13 and (lane>>24)&255==4
            with tempfile.TemporaryDirectory() as temp:
                dst=Path(temp)/'regular'
                correct=configure(dst,'all5')
                sim['corrected']=REPLAY['replay'](dst,correct,data)
        if name=='flip':
            assert sim['wrong']=='1000'
    result=dict(name=name,half_step=k,verdict='counterexample' if neg else 'proved_at_bound',
                model=digest(path/'quad.btor'),parameters=(SPAN if name in SPAN else CASES)[name],simulation=sim,
                fixture=cfg['fixture'],contract=cfg['contract'])
    print('PASS',name,k,result['verdict'],flush=True)
    return cfg['source'],result


def main():
    if not __debug__:
        sys.exit('Enable assertions')
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('output',type=Path)
    ap.add_argument('--jobs',type=int,choices=[1,2],default=1)
    ap.add_argument('--review',action='store_true')
    ap.add_argument('--span',action='store_true',help='check every prefix length and the one-clock gap')
    ap.add_argument('--cases',nargs='+',choices=list(CASES)+list(SPAN))
    args=ap.parse_args()
    out=args.output.resolve()
    out.mkdir(parents=True,exist_ok=True)
    names=args.cases or list(SPAN if args.span else CASES)
    with ThreadPoolExecutor(args.jobs) as workers:
        results=list(workers.map(lambda key:check(out,key,args.review),names))
    if args.cases:
        return
    sources={}
    for src,_ in results:
        for name,h in src.items():
            assert h==digest(ROOT/name)
            sources[name]=h
    for p in (HERE/'run.py',HERE/'replay.py',HERE.parent/'service/run.py'):
        sources[str(p.relative_to(ROOT))]=digest(p)
    versions={}
    for cmd in (['yosys','-V'],['btormc','--version'],['iverilog','-V']):
        versions[cmd[0]]=subprocess.check_output(cmd,stderr=subprocess.STDOUT,text=True).splitlines()[0]
    summary=dict(source=sources,versions=versions,cases=[v for _,v in results])
    (out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')


if __name__=='__main__':
    main()
