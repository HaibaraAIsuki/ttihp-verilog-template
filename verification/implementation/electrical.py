#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Compare extracted electrical checks, including antenna loads, without changing limits."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import re
import runpy

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
HISTORY=ROOT/'evidence/v10/electrical'
PINS=('clkbuf_6_6__f_clk_regs/X','wire19557/X','_34321_/Y','_31973_/Y','_34379_/Y',
      '_48554_/Y','wire19550/X','place14996/X','wire15901/X',
      'clkbuf_6_1__f_clk_regs/X','place14306/X')
KINDS={'capacitance':'cap','fanout':'fanout','slew':'slew'}
TCL='''
set sta_report_default_digits 9
foreach pin {'''+ ' '.join(PINS) +'''} {
    puts "DRIVER $pin"
    set p [get_pins $pin]
    report_net [get_full_name [get_nets -of_objects $p]] -digits 9
}
puts RULES
report_check_types -max_capacitance -max_count 999999 -format end -digits 9 -no_line_splits
report_check_types -max_fanout -max_count 999999 -format end -digits 9 -no_line_splits
report_check_types -max_slew -max_count 999999 -format end -digits 9 -no_line_splits
puts "DUTY COMPLETE"
'''


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def load(p):
    return json.loads(p.read_bytes())

PROFILE=sha(HERE/'electrical_profiles.json')
assert PROFILE=='4389945932d0053fe677a937cfedaa4dcf063cf6f9313ad32d5cd88d9523bad2'
PROFILES=load(HERE/'electrical_profiles.json')
J3,G1=PROFILES['J3'],PROFILES['G1']
G1_PINS=tuple(G1['pins'])
assert len(set(G1_PINS))==len(G1_PINS)==14
G1_RTL={k[4:]:h for k,h in G1['source'].items() if k.startswith('src/') and k.endswith('.v')}
G1_PLAN={k[11:]:h for k,h in G1['source'].items() if k.startswith('physical10/')}
assert len(G1_RTL)==11 and len(G1_PLAN)==19


def rtl(root):
    return {p.name:sha(p) for p in sorted((root/'src').glob('*.v'))}


def generation(files):
    digest=hashlib.sha256(json.dumps(files,sort_keys=True).encode()).hexdigest()
    if files==G1_RTL:
        return 'G1'
    if digest==J3['rtl']:
        return 'J3'
    if digest==PROFILES['release_rtl']:
        return 'release'
    raise AssertionError('Unknown RTL source manifest')


def pins_for(family):
    assert family in ('J3','G1','release')
    return G1_PINS if family=='G1' else PINS


def record_family(name):
    if name=='selected' or re.fullmatch(r'ghx[1-9][0-9]*',name):
        return 'G1'
    if name=='release':
        return 'release'
    assert name in J3['repairs'] or name in ('jhx1','jhx2','jhx3'), name
    return 'J3'


def original_record():
    path=HISTORY/'jhx1.json'
    assert sha(path)==J3['jhx1']
    return load(path)


def physical_source(project,repair):
    expected=G1['source']|{'physical10/repair.tcl':repair}
    assert {k:sha(project/k) for k in expected}==expected
    assert rtl(project)==G1_RTL
    assert {p.name:sha(p) for p in (project/'physical10').iterdir()
            if p.suffix in ('.json','.tcl')}==G1_PLAN|{'repair.tcl':repair}
    return expected


def parse(body,metrics,corner,official,pins=PINS):
    nets,details=body.split('RULES\n')
    probes={}
    for item in nets.split('DRIVER ')[1:]:
        name=item.splitlines()[0]
        assert name in pins and name not in probes
        def get(pattern):
            x,=re.findall(pattern,item,re.M)
            return x
        driver=get(r'^ '+re.escape(name)+r' output \((\S+)\)')
        loads=int(get(r'^ Number of loads: (\d+)$'))
        inputs=re.findall(r'^ (\S+) input \((\S+)\)',item,re.M)
        assert get(r'^ Number of drivers: (\d+)$')=='1' and len(inputs)==loads
        probes[name]=dict(master=driver,net=get(r'^Net (\S+)$'),loads=loads,
                          diodes=sum(c.endswith('_antennanp') for n,c in inputs),
                          wire_pF=max(map(float,get(r'^ Wire capacitance: ([\d.-]+)$').split('-'))))
    assert set(probes)==set(pins)
    sections=re.split(r'^max (capacitance|fanout|slew)\s*$',details,flags=re.M)
    assert len(sections)==7
    rules={}
    failed=set()
    for label,block in zip(sections[1::2],sections[2::2],strict=True):
        k=KINDS[label]
        seen=set()
        violations=[]
        worst=None
        for line in block.splitlines():
            if not line.endswith(('(MET)','(VIOLATED)')):
                continue
            fields=line.split()
            # In this STA build a fanout slack of -1 can be printed
            # as a blank. Recover it only from the exact integer counts
            # and an explicit failure. Keep all failed pins in the record.
            if len(fields)==4:
                name,a,b,status=fields
                assert k=='fanout' and status=='(VIOLATED)' and int(b)==int(a)+1,line
                c='-1'
            else:
                name,a,b,c,status=fields
            assert name not in seen
            seen.add(name)
            limit,value,slack=map(float,(a,b,c))
            assert abs(limit-value-slack)<1e-5 and (slack>=0)==(status=='(MET)'),line
            record=dict(limit=limit,value=value,slack=slack)
            if worst is None or slack<worst['slack']:
                worst=dict(pin=name,**record)
            if name in probes:
                probes[name][k]=record
            if status=='(VIOLATED)':
                violations.append(dict(pin=name,**record))
                failed.add(name)
        assert len(seen)>(100000 if k=='slew' else 30000)
        assert len(violations)==metrics[f'design__max_{k}_violation__count__corner:{corner}']
        rules[k]=dict(count=len(seen),worst=worst,failed=violations)
    assert set(rules)==set(KINDS.values())
    for probe in probes.values():
        assert probe['loads']==probe['fanout']['value']
        assert probe['wire_pF']<=probe['cap']['value']
    assert failed=={line.split()[0] for line in official.read_text().splitlines() if '(VIOLATED)' in line}
    return dict(probes=probes,rules=rules,original_checks=sha(official),
                report=hashlib.sha256(body.encode()).hexdigest())


def run(project,out):
    files=rtl(project)
    family=generation(files)
    assert family in ('J3','G1')
    pins=pins_for(family)
    if family=='G1':
        physical_source(project,sha(project/'physical10/repair.tcl'))
    s=runpy.run_path(str(HERE/'duty/sweep.py'))
    pdk=s['PDK']
    out.mkdir(parents=True)
    run=project/'runs/wokwi'
    sta,=run.glob('*-openroad-stapostpnr')
    stage,=run.glob('*-project-electrical')
    metrics,_=s['prepare'](project,out,pdk)
    assert metrics==load(stage/'state_in.json')['metrics']
    assert all(metrics[x]==0 for x in ('route__drc_errors','antenna__violating__nets',
                                       'antenna__violating__pins','design__disconnected_pin__count'))
    data=load(out/'sources.json')
    records={}
    for c,libs in s['REF']['corners'].items():
        lib,=(pdk/Path(k).relative_to(s['PDKMNT']) for k in libs if 'stdcell' in k)
        assert re.search(r'\bdefault_max_fanout\s*:\s*8\s*;',lib.read_text())
        base=out/('50-'+c)
        assert 'set_max_fanout 10.0000 [current_design]' in (base/'clock.sdc').read_text()
        tcl=base/'run.tcl'
        tcl.write_text(tcl.read_text().split('set sta_report_default_digits')[0]+TCL.replace(' '.join(PINS),' '.join(pins)))
        s['replay'](project,out,pdk,(50,c))
        with gzip.open(base/'sta.log.gz','rt') as source:
            records[c]=parse(source.read(),metrics,c,sta/c/'checks.rpt',pins)
    inputs={k:sha(project/k) for k in ('librelane_plugin_ppe.py','isolate.tcl','src/config_merged.json')}
    before,=run.glob('46-*/*.def')
    assert rtl(project)==files and len(files)==11
    summary=dict(generation=family,profile=PROFILE,corners=records,before=sha(before),rtl=files,views=data['sha256'],inputs=inputs,
                 plan={p.name:sha(p) for p in sorted((project/'physical10').iterdir()) if p.is_file()},
                 script=sha(Path(__file__)),clock=s['REF']['active_SDC'],technology=sha(HERE/'duty/reference.json'),
                 setup=metrics['timing__setup__ws'],hold=metrics['timing__hold__ws'])
    # Reproduction directories need not use the original trial name.
    name=project.name
    if not re.match(r'^(?:[jkg]hx|selected)',name):
        if family=='G1':
            name='ghx1'
        elif 'repair.tcl' in summary['plan']:
            name,=(k for k,h in J3['repairs'].items() if h==summary['plan']['repair.tcl'])
        else:
            name,=(k for k,h in J3['isolate'].items() if h==inputs['isolate.tcl'])
    check_record(name,summary,original_record())
    (out/'electrical.json').write_text(json.dumps(summary,indent=2)+'\n')
    display(project.name,summary)


def display(name,d):
    pins=pins_for(generation(d['rtl']))
    for c,report in d['corners'].items():
        probes=report['probes']
        fail=[len(report['rules'][k]['failed']) for k in ('fanout','cap','slew')]
        print(name,c,fail,'loads',probes[pins[0]]['loads'],'caps',
              *[round(probes[k]['cap']['value'],6) for k in pins[1:3]])


def check_plan(name,d,original):
    family=record_family(name)
    assert generation(d['rtl'])==family
    if family=='G1':
        assert d['before']==G1['before']
        inputs={k:G1['source'][k] for k in ('librelane_plugin_ppe.py','isolate.tcl')}
        assert d['inputs']==inputs|{'src/config_merged.json':G1['merged']}
        repair=d['plan']['repair.tcl']
        assert re.fullmatch('[0-9a-f]{64}',repair) and d['plan']==G1_PLAN|{'repair.tcl':repair}
        return
    # The archived stage-46 DEF and JHX1 inputs identify pre-FENCE J3.
    # Each isolate digest was checked against the original Tcl derivation.
    assert family=='J3' and d['rtl']==original['rtl'] and d['before']==original['before']
    if name.startswith('khx'):
        isolate=J3['isolate']['khx']
        assert d['plan']==original['plan']|{'repair.tcl':J3['repairs'][name]}
    else:
        isolate=J3['isolate'][name]
        extra={'jhx1':set(),'jhx2':{'place5.tcl','tailpad.tcl'},
               'jhx3':{'place5.tcl','tailpad.tcl','size6.tcl','moveone.tcl','place6.tcl'}}[name]
        assert original['plan'].items()<=d['plan'].items()
        assert set(d['plan'])-set(original['plan'])==extra
    assert d['inputs']==original['inputs']|{'isolate.tcl':isolate}


def check_record(name,d,original):
    check_plan(name,d,original)
    family=record_family(name)
    if d['script']==J3['extractor']:
        assert family=='J3' and 'generation' not in d and 'profile' not in d
    else:
        assert d['script']==sha(Path(__file__))
        assert d['generation']==family and d['profile']==PROFILE
    ref=HERE/'duty/reference.json'
    assert d['technology']==sha(ref)==original['technology']
    assert d['clock']==load(ref)['active_SDC']==original['clock']
    assert set(d['views'])==set(original['views'])
    assert set(d['corners'])==set(load(ref)['corners'])
    pins=pins_for(family)
    for r in d['corners'].values():
        assert set(r['probes'])==set(pins)
        assert set(r['rules'])==set(KINDS.values())
        for probe in r['probes'].values():
            assert probe['loads']==probe['fanout']['value']
            assert probe['wire_pF']<=probe['cap']['value']
        for k,rule in r['rules'].items():
            failed={v['pin']:v for v in rule['failed']}
            assert len(failed)==len(rule['failed'])
            for sample in [rule['worst'],*rule['failed'],*(p[k] for p in r['probes'].values())]:
                assert abs(sample['limit']-sample['value']-sample['slack'])<1e-5
            for pin,probe in r['probes'].items():
                assert (pin in failed)==(probe[k]['slack']<0)
                if pin in failed:
                    assert failed[pin]==dict(pin=pin,**probe[k])
            assert (rule['worst']['slack']<0)==bool(rule['failed'])
            assert rule['count']>(100000 if k=='slew' else 30000)
            assert all(f['slack']<0 for f in rule['failed'])
            if name=='selected':
                assert not rule['failed']
        clk,a,b=(r['probes'][x] for x in pins[:3])
        assert clk['fanout']['limit']==8 and clk['loads']-clk['diodes']==6
        if name=='jhx1':
            assert clk['loads']==10 and clk['diodes']==4
            assert all(x['cap']['value']>.35 and abs(x['cap']['limit']-.3)<1e-6 for x in (a,b))
        if name=='selected':
            assert clk['loads']<=8 and d['setup']>=0 and d['hold']>=0
            assert all(x['cap']['slack']>=0 and x['slew']['slack']>=0 for x in r['probes'].values())


def check_selected(latest):
    site=ROOT/'evidence/v10/physical/selected'
    view=load(site/'original.json')
    assert set(latest['views'].values())<=set(view.values())
    assert latest['views']==load(site/'duty/sources.json')['sha256']
    source=physical_source(ROOT,latest['plan']['repair.tcl'])
    frozen=load(site/'frozen.json')
    assert frozen['source']==source and frozen['tt_template']==G1['tt_template']
    assert latest['rtl']==rtl(ROOT)
    for key in ('isolate.tcl','librelane_plugin_ppe.py'):
        assert sha(ROOT/key)==latest['inputs'][key]


def review():
    table={p.stem:load(p) for p in HISTORY.glob('*.json')}
    original=original_record()
    for name,d in sorted(table.items()):
        check_record(name,d,original)
        display(name,d)
    check_selected(table['selected'])
    print('PASS original and selected electrical screens under the same constraints')


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Enable assertions.')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--extract',nargs=2,type=Path,metavar=('PROJECT','OUTPUT'))
    a=p.parse_args()
    if a.extract:
        run(*(v.resolve() for v in a.extract))
    else:
        review()
