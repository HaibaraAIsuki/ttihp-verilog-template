#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Audit archived RTL proof records, inputs and the links between SPI contracts."""
from collections import Counter
import csv
import hashlib
from itertools import product
import json
from pathlib import Path
import runpy
import tempfile

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'evidence/v10'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inputs(items):
    assert len(items)>=5
    for k,h in items.items():
        p=ROOT/k
        assert p.resolve().is_relative_to(ROOT) and sha(p)==h,k


def get(name):
    doc=json.loads((DATA/(name+'.json')).read_bytes())
    for key in ('sources','source'):
        if key in doc:
            inputs(doc[key])
    return doc


def general():
    for part in ('formal','retirement'):
        rows=[line.split('  ',1) for line in (DATA/part/'inputs.sha256').read_text().splitlines()]
        hashes={n:h for h,n in rows}
        assert len(hashes)==len(rows)
        inputs(hashes)
    q=get('formal/summary')
    assert q['chip_assertions']==1030 and q['vendor_models']
    condition,=q['chip_assumptions']
    assert 'boot.vh' in condition
    with (DATA/'formal/jobs.csv').open() as f:
        jobs=list(csv.DictReader(f))
    assert len(jobs)==len({j['task'] for j in jobs})==q['total']==56
    assert Counter(j['type'] for j in jobs)==q['jobs']==dict(prove=18,bmc=12,cover=17,negative=9)
    assert sum(int(j['cover_hits']) for j in jobs)==q['cover_hits']==133
    for j in jobs:
        assert j['status']==('FAIL' if j['type']=='negative' else 'PASS')
        assert (j['type']=='cover')==(int(j['cover_hits'])>0)
    cpu=get('retirement/summary')
    assert sha(DATA/'retirement/inputs.sha256')==cpu['inputs_sha256']
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)
        runpy.run_path(str(ROOT/'verification/retirement/contract.py'))['build'](ROOT,p)
        assert sha(p/'contract.vh')==cpu['contract_sha256']
        assert (p/'contract.vh').read_text().count('`BOUND(')==69
    tests=cpu['jobs']
    assert cpu['directed']==36 and len(tests)==10
    assert len(tests['dispatch_cover']['reached'])==27 and len(tests['effect_goals']['reached'])==64
    assert tests['dispatch_prove']['boundary_assumptions']==0
    assert {k for k,v in tests.items() if v['status']=='FAIL'}=={'effect_mutate'}
    for key,job in tests.items():
        assert job['status']==('FAIL' if key=='effect_mutate' else 'PASS')
        if key.startswith('effect_'):
            assert job['boundary_assumptions']==69
    print('PASS 56 RTL jobs, 133 cover goals, CPU contract regenerated, 10 retirement jobs')


def read_suite():
    quad=get('quad/summary')['cases']
    assert len(quad)==6 and all(v['address_bits']==28 for v in quad)
    assert sorted(r['checked_half_step'] for r in quad if r['verdict']=='proved_at_bound')==[2842,2888,2906,2952]
    assert {r['name'] for r in quad if r['verdict']=='counterexample'}=={'early_peak','flipped_bit'}
    group=get('service/summary')
    cases={v['case']:v for v in group['cases']}
    assert len(cases)==len(group['cases'])==8
    expected=dict(cold=2194,idle=2,peak=648,reserve=712,peak_skew=694,reserve_skew=758,
                  lost_word=2194,short_tail=624)
    for key,bound in expected.items():
        v=cases[key]
        assert v['half_step']==bound==v['cycles']*2
        assert v['verdict']==('established' if key=='cold' else
                              'counterexample' if key in ('lost_word','short_tail') else 'closed')
    runs=get('service/schedules')
    assert runs['contract']==group['contract']
    schedules=set()
    assert len(runs['cases'])==129
    for v in runs['cases']:
        assert v['bound']==2*v['cycles']
        if v['name']=='delay_control':
            assert v['verdict']=='counterexample' and v['example_mismatch']=='1111'
        else:
            assert v['verdict']=='closed' and v['example_mismatch']=='0000'
            assert v['low']==dict(peak=5,reserve=6)[v['profile']]
            schedules.add(v['name'])
    assert schedules=={f'{mode}-{idx:02d}-{prefix}{gap}' for mode,idx,prefix,gap in
                       product(('peak','reserve'),range(16),range(2),range(2))}
    print('PASS joint READ, idle and burst closure, 128 schedules, five counterexamples')
    return group['contract']


def commands(service,span):
    q=get('commands/'+('span' if span else 'summary'))
    runs={v['name']:v for v in q['cases']}
    bounds=(dict(all5=648,all6=712,gap=2,abort13=648) if span else
            dict(cold=2194,peak=648,reserve=712,strict=648,strict_reserve=712,early=648,flip=648))
    assert runs.keys()==bounds.keys() and len(runs)==len(q['cases'])
    for key,v in runs.items():
        assert v['half_step']==bounds[key]
        sim=v['simulation']
        negative=key in ('strict','strict_reserve','early','flip','abort13')
        assert v['verdict']==('counterexample' if negative else 'proved_at_bound')
        if not negative:
            assert sim['wrong']==sim['missing']=='0000' and sim['engine']=='1111'
            assert sim['invariant' if key=='cold' else 'ready']=='1'
            if key=='cold':
                assert sim['memory']=='1111'
            record=v['contract'].copy()
            status=record.pop('status')
            if key=='cold':
                assert status=='x==tx==0 on all four lanes'
            else:
                assert status.startswith('initial x and tx free')
                assert ('absent lanes' in status)==span
                engine=record['engine'].copy()
                assert engine.pop('drive_value[2:0]')==0 and 'drive_value' not in engine
                engine['drive_value']=0
                record['engine']=engine
            assert record==service
        elif key.startswith('strict') or key=='abort13':
            corrected=sim['corrected']
            assert sim['packet']==corrected['packet']
            assert corrected['ready']=='1' and corrected['wrong']==corrected['missing']=='0000'
            if key=='abort13':
                # The 13-bit 0x04 control changes only the expected final
                # X and TX. No response bit is driven by this command.
                lane=(int(sim['packet'],16)>>76)&((1<<38)-1)
                assert lane>>32==13 and (lane>>24)&255==4
                assert sim['wrong']=='0000' and sim['missing']=='0100'
                assert sim['ready']=='1' and sim['engine']=='1111'
            else:
                assert sim['ready']=='0' and sim['wrong']==sim['missing']=='0000'
        else:
            assert sim['wrong']==dict(flip='1000',early='0001')[key]
    print('PASS',len(runs),'prefix' if span else 'command','records and service-state binding')


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Enable assertions.')
    general()
    contract=read_suite()
    commands(contract,False)
    commands(contract,True)
