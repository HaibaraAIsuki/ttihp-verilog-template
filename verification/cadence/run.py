#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Four mode-0 masters with independent 5/5 and 6/4 choices on every bit."""
import argparse
import json
from pathlib import Path
import re
import runpy
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
BUILD = runpy.run_path(str(HERE/'build.py'))
CMD = runpy.run_path(str(HERE.parent/'commands/run.py'))
make, digest, ROOT = (BUILD[k] for k in ('make', 'digest', 'ROOT'))
run, simulate_packet, witness = CMD['run'], CMD['REPLAY']['replay'], CMD['REPLAY']['witness']
ARCHIVE = ROOT/'evidence/v10/commands/cadence.json'
NAMES = ('edges','early')
decode = runpy.run_path(str(HERE/'pins.py'))['decode']
TERMINAL = runpy.run_path(str(HERE/'terminal.py'))


def replay(path,cfg,packet,early=False):
    result=simulate_packet(path,cfg,packet,early)
    result.update(decode(path,cfg,packet,early))
    return result


def example(phase):
    lanes = [(0x03007fa5,32), (0x05000101,16), (0x030042a0,32), (0x06000000,8)]
    return sum(((word+(n<<32))<<(i*38))+((phase^(i*0x55555555))<<(152+32*i))
               for i,(word,n) in enumerate(lanes))


def fixtures(early):
    with tempfile.TemporaryDirectory() as temp:
        p = Path(temp)/'chip'
        cfg = make(p,early)
    for src in [HERE/'run.py', HERE/'pins.py', HERE/'symbolic.cpp', HERE/'terminal.py', HERE.parent/'commands/run.py',
                HERE.parent/'commands/replay.py', HERE.parent/'service/run.py']:
        cfg['source'][str(src.relative_to(ROOT))]=digest(src)
    return cfg


def replay_early(raw, path, cfg):
    # The mutation applies only to the first response bit after a 5/5 slot begins.
    lane = (raw>>76) & ((1<<38)-1)
    n, word = lane>>32, lane&0xffffffff
    assert 25<=n<=32 and word>>15==0x600 and (raw>>(152+64+24))&1==0
    r = replay(path, cfg, raw, True)
    assert r['wrong']=='0100'
    error, = re.findall(r'^FAIL lane\s+(\d+) tick\s+(\d+) n', (path/'sim.log').read_text(),re.M)
    # The sticky failure is visible to the replay one tick after the comparison.
    assert (int(error[0]), int(error[1])-1)==(2,cfg['initial_tick']+16+24*10+4)
    with tempfile.TemporaryDirectory() as dest:
        d=Path(dest)/'normal'
        r['corrected']=replay(d,make(d,False),raw)
    assert r['pins_sha256']==r['corrected']['pins_sha256'] and r['lanes']==r['corrected']['lanes']
    return r


def decide(source, early):
    # Cross-check exactly the same BTOR2 file, with a different algorithm.
    with tempfile.TemporaryDirectory() as t:
        binary=Path(t)/'decision'
        subprocess.run(['c++','-std=c++17','-Wall','-Wextra','-Werror','-O3',
                        HERE/'symbolic.cpp','-o',binary],check=True)
        result=subprocess.check_output([binary,source,NAMES[int(early)]],text=True).strip()
        assert result=='PASS bound 712 bad == '+('early_READ2' if early else 'false')
        return result


def symbolic(data):
    for i,name in enumerate(NAMES):
        case=data['cases'][name]
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'again'
            cfg=make(p,bool(i))
            run(p,'out.log','yosys','-Q','-ql','build.log','model.ys')
            model=p/'quad.btor'
            assert case['model']==digest(model)
            CMD['audit'](model.read_text(),True)
            witness(model.read_text(),None,cfg)
            result=decide(model,bool(i))
            assert case['decision']==result
            print(result,flush=True)


def evaluate(path, early, review):
    if not review:
        make(path, early)
        run(path,'out.log','yosys','-Q','-ql','build.log','model.ys')
        run(path,'btor.log','btormc','-v','-kmin','712','-kmax','712','quad.btor')
    cfg=json.loads((path/'setup.json').read_text())
    assert cfg['half_step']==712 and cfg['finish']==cfg['initial_tick']+356
    for name, h in cfg['fixture'].items():
        assert digest(path/name)==h
    with tempfile.TemporaryDirectory() as dest:
        test=Path(dest)/'again'
        assert make(test,early)==cfg
        run(test,'out.log','yosys','-Q','-ql','build.log','model.ys')
        assert digest(path/'quad.btor')==digest(test/'quad.btor')
    text=(path/'quad.btor').read_text()
    CMD['audit'](text,True)
    log=(path/'btor.log').read_text()
    assert '1 bad, 0 constraints' in log
    assert 'calling BMC on 1 properties from bound 712 up-to maximum bound k = 712' in log
    assert 'checking forward frame bad state property 0 at bound k = 712' in log
    if early:
        assert 'bad state property 0 reachable at bound k = 712 SATISFIABLE' in log
        trace,=re.findall(r'^sat\nb0\n.*?^\.\n', log,re.M|re.S)
        assert '\n#712\n' in trace and '\n@712\n' in trace
        (path/'witness.btor').write_text(trace)
        run(path,'recheck.log','btorsim','-c','quad.btor','witness.btor')
        raw=witness(text,trace,cfg)
        sims=[replay_early(raw,path,cfg)]
        terminal=TERMINAL['verify'](text,trace,True)
    else:
        assert 'bad state property 0 at bound k = 712 UNSATISFIABLE' in log
        witness(text,None,cfg)  # Verify the width and absence of packet constraints.
        sims=[replay(path,cfg,example(i*0x55555555)) for i in range(4)]
        trace=TERMINAL['concrete'](text,example(0xaaaaaaaa),76042)
        terminal=TERMINAL['verify'](text,trace,False)
    return dict(setup=fixtures(early), outcome='counterexample' if early else 'proved_at_bound',
                model=digest(path/'quad.btor'), log=digest(path/'btor.log'), simulations=sims,
                terminal=terminal, decision=decide(path/'quad.btor',early))


def check(data, simulate):
    assert set(data['cases'])==set(NAMES)
    ref=json.loads((ARCHIVE.parent/'span.json').read_text())
    base,=[r for r in ref['cases'] if r['name']=='all6']
    for i,name in enumerate(NAMES):
        result=data['cases'][name]
        cfg=fixtures(bool(i))
        assert cfg==result['setup'] and cfg['contract']==base['contract']
        assert cfg['packet_bits']==152+128 and cfg['edge_choices']==128
        assert cfg['half_step']==712 and cfg['cycles']==356
        assert all(re.fullmatch('[0-9a-f]{64}',result[k]) for k in ('model','log'))
        assert result['decision']=='PASS bound 712 bad == '+('early_READ2' if i else 'false')
        terminal=result['terminal']
        assert terminal['frame']==712 and terminal['bad']==bool(i) and terminal['converse_rejected']
        assert re.fullmatch('[0-9a-f]{64}',terminal['trace'])
        sims=result['simulations']
        for row in sims:
            assert re.fullmatch('[0-9a-f]{64}',row['pins_sha256']) and len(row['lanes'])==4
            packet=int(row['packet'],16)
            assert 0<=packet<(1<<280)
            for lane,obs in enumerate(row['lanes']):
                n=(packet>>(38*lane+32))&63
                length=n if n<=32 else 0
                high=(packet>>(152+32*lane))&((1<<length)-1)
                assert obs['length']==n and obs['low6']==high.bit_count()
                assert obs['low5']+obs['low6']==length and 0<=obs['response']<=8
        if i:
            assert result['outcome']=='counterexample'
            sim,=sims
            assert sim['wrong']=='0100' and sim['corrected']['wrong']=='0000'
            for key in ('packet','pins_sha256','lanes'):
                assert sim[key]==sim['corrected'][key]
            for row in (sim,sim['corrected']):
                assert row['ready']=='1' and row['engine']=='1111' and row['missing']=='0000'
            raw=int(sim['packet'],16)
            lane=(raw>>76)&((1<<38)-1)
            assert 25<=lane>>32<=32 and (lane&0xffffffff)>>15==0x600 and (raw>>240)&1==0
            if not simulate:
                continue
            with tempfile.TemporaryDirectory() as dest:
                p=Path(dest)/'early'
                assert sim==replay_early(int(sim['packet'],16),p,make(p,True))
        else:
            assert result['outcome']=='proved_at_bound'
            assert [int(sim['packet'],16) for sim in sims]==[example(j*0x55555555) for j in range(4)]
            for sim in sims:
                assert sim['wrong']==sim['missing']=='0000' and sim['ready']=='1' and sim['engine']=='1111'
            if not simulate:
                continue
            with tempfile.TemporaryDirectory() as dest:
                p=Path(dest)/'valid'
                make(p,False)
                assert sims==[replay(p,cfg,example(j*0x55555555)) for j in range(4)]
    print('PASS 128 independent edge choices at half-step 712, early failure and corrected replay')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('path',nargs='?',type=Path)
    parser.add_argument('--review',action='store_true')
    parser.add_argument('--replay',action='store_true',help='replay recorded packets in Icarus')
    parser.add_argument('--symbolic',action='store_true',help='rebuild and re-evaluate both BTOR2 models')
    args=parser.parse_args()
    if args.path is None:
        data=json.loads(ARCHIVE.read_text())
        check(data,args.replay)
        if args.symbolic:
            symbolic(data)
        return
    cases={}
    for i,name in enumerate(NAMES):
        cases[name]=evaluate(args.path/name,bool(i),args.review)
    data=dict(cases=cases,versions={})
    for cmd in (['yosys','-V'],['btormc','--version'],['iverilog','-V'],['c++','--version']):
        data['versions'][cmd[0]]=subprocess.check_output(cmd,stderr=subprocess.STDOUT,text=True).splitlines()[0]
    check(data,True)
    (args.path/'summary.json').write_text(json.dumps(data,indent=2)+'\n')


if __name__=='__main__':
    if not __debug__:
        sys.exit('Enable assertions.')
    main()
