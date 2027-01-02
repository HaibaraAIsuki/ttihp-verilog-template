#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Audit the stronger 2+2 control against matched V10, and tabulate the timing budget."""
import argparse
import csv
import hashlib
import io
import json
import lzma
from pathlib import Path
import runpy
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
EVIDENCE = ROOT/'evidence/v10'
FAST = ROOT/'verification/v10/performance'
REPLAY = runpy.run_path(str(FAST/'check.py'))
DECODE = REPLAY['decode']
DATA = EVIDENCE/'control'


def read(path):
    return json.loads(path.read_text())


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def profiles(book, name):
    return [item for i in range(4) for item in book['sets'][name+str(i)]]


def validate(temp, book, reference, rerun):
    folder = DATA
    DECODE.__globals__.update(oracle=temp/'oracle', mode='pair')
    subprocess.run(['cc','-O3','-Wall','-Werror',FAST/'oracle.c','-o',temp/'oracle'],check=True)
    with (EVIDENCE/'frontend/cycles.csv').open() as f:
        fast, = [row for row in csv.DictReader(f) if row['core']=='selected' and row['image']=='fast']
    control = read(folder/'control.json')
    assert len(control['launch'])==9 and len(control['phases'])==30
    trial, = [r for r in control['launch'] if r['label']=='dense' and r['unroll']==32]
    assert trial['boot_sha256']==book['boot_sha256']
    assert trial['launch']==10744 and int(fast['launch'])==9917
    assert book['clock_hz']==50000000 and float(book['routed_estimate_MHz'])>50
    assert book['wrapper_sha256']==digest(REPLAY['wrapper']())
    assert book['rtl']==read(EVIDENCE/'performance/pair/measurements.json')['rtl']
    assert len(book['rtl'])==11
    if reference:
        for file,sha in book['rtl'].items():
            assert digest((reference/'src'/file).read_bytes())==sha
    pad = io.BytesIO(lzma.decompress((folder/'pad.xz').read_bytes()))
    smoke = lzma.decompress((folder/'simulation.xz').read_bytes())
    sets = {}
    for key,forms in book['sets'].items():
        rows = [DECODE(name,request,raw,pi) for name,request,raw,pi,*_ in forms]
        sets[key]=rows
        assert len({r['name'] for r in rows})==len(rows)
        if key=='capture':
            assert len(rows)==6
            for rec,form in zip(rows,forms,strict=True):
                data=pad.read(65536)
                assert digest(data)==form[-1]
                REPLAY['check_capture'](data,rec)
        elif key=='smoke':
            assert len(rows)==8 and all(form[2]==form[4] for form in forms)
            assert sum(r['bad_groups'] for r in rows)==1
            REPLAY['check_smoke'](rows,forms,smoke)
        elif key=='negative':
            assert [r['inject'] for r in rows]==list(range(1,16))
            assert all(r['bad_groups']==1 for r in rows)
    assert not pad.read()
    assert len(sets)==15 and sum(map(len,sets.values()))==145
    if rerun:
        model = runpy.run_path(str(HERE/'build.py'))['build'](temp/'images/pair')
        assert model['boot_sha256']==book['boot_sha256']
        REPLAY['simulate'](temp/'pair',book,reference/'src',smoke)
    print('PASS release with dense firmware, 145 reports, 393216 readback bytes and 4096 pin samples')
    return sets


def comparison(book, rows):
    earlier = read(EVIDENCE/'performance/pair/measurements.json')
    matched = read(EVIDENCE/'performance/matched/measurements.json')
    expanded = read(EVIDENCE/'performance/full/measurements.json')
    assert book['wrapper_sha256']==matched['wrapper_sha256']==earlier['wrapper_sha256']
    assert matched['rtl']==expanded['rtl']
    for file,sha in matched['rtl'].items():
        assert digest((ROOT/'src'/file).read_bytes())==sha
    assert matched['boot_sha256']==expanded['boot_sha256']
    for key,length,old,new in [('grid',36,(21,15),(23,17)),('corners',40,(1,1),(5,4))]:
        assert len(rows[key])==length
        controls, variants = (b['sets'][key] for b in (book,matched))
        assert [r[:2] for r in controls]==[r[:2] for r in variants]
        trials=[DECODE(*form) for form in variants]
        for points,expected in [(rows[key],old),(trials,new)]:
            assert tuple(sum(row[k]==0 for row in points)
                         for k in ['bad_groups','conservative_bad'])==expected
        for k in ('bad_groups','conservative_bad'):
            assert all(b[k]==0 or a[k]!=0 for a,b in zip(rows[key],trials,strict=True))
        print(f'{key}: nominal and one tick early, dense {old}, V10 {new}, {length} timings')
    summary = {}
    for key in ('peak','reserve'):
        baseline, dense, upgrade, full = [profiles(b,key) for b in (earlier,book,matched,expanded)]
        assert len(baseline)==len(upgrade)==len(full)==len(dense)==16
        # The entire 320-byte response, including the four ordered signatures,
        # diagnostic counts, latency and command echo, must be identical.
        assert [r[:3] for r in dense]==[r[:3] for r in upgrade]
        decoded = []
        for group,mode in [(baseline,'pair'),(dense,'pair'),(upgrade,'matched'),(full,'full')]:
            DECODE.__globals__['mode']=mode
            results=[DECODE(*form) for form in group]
            for idx,r in enumerate(results):
                assert r['groups']==r['overlap']==2**21 and not r['bad_groups']
                assert r['name']==key+str(idx) and r['inject']==0
                assert r['conservative_bad']==(2**21 if key=='peak' else 0)
            decoded.append(results)
        base,strong,new,large=decoded
        diff=[]
        for a,b,c,d in zip(*decoded,strict=True):
            assert a['seed']==b['seed']==c['seed']==d['seed']
            assert b['elapsed_ticks']==c['elapsed_ticks']==d['elapsed_ticks']
            assert a['groups']==b['groups'] and b['lanes']==c['lanes']
            for x,y in zip(a['lanes'],b['lanes'],strict=True):
                for field in ('signature','phase_offset','fraction'):
                    assert x[field]==y[field]
                assert y['fraction']==0 and y['high']==4 and y['low']==(5 if key=='peak' else 6)
            diff.append((a['elapsed_ticks']-c['elapsed_ticks'])//2**21)
        assert all((a['elapsed_ticks']-c['elapsed_ticks'])%2**21==0 for a,c in zip(base,new,strict=True))
        assert sum(10*d>623 for d in diff)==14 and min(diff)==61 and max(diff)==64
        assert max(623//d+1 for d in diff)==11
        # Replaying the slower waveforms on V10 and the optimized pair isolates
        # the effect of changing the lead and duty cycle. Early counts may differ.
        for obj,mode in [(matched,'matched'),(book,'pair')]:
            DECODE.__globals__['mode']=mode
            fixed=obj['sets']['common'+key+'0']
            assert [r[:2] for r in fixed]==[r[:2] for r in baseline[:4]]
            for old,form in zip(base[:4],fixed,strict=True):
                item=DECODE(*form)
                assert old['elapsed_ticks']==item['elapsed_ticks'] and item['bad_groups']==0
                assert old['groups']==item['groups']==item['overlap']==2**21
                assert [x['signature'] for x in old['lanes']]==[x['signature'] for x in item['lanes']]
        summary[key]={}
        for label,series in zip(('original','dense','matched','expanded'),decoded,strict=True):
            size=4*sum(x['groups'] for x in series)
            ticks=sum(x['elapsed_ticks'] for x in series)
            ns=sum(x['wall_ns'] for x in series)
            assert size==128*2**20
            item=dict(bytes=size,ticks=ticks,ticks_per_group=4*ticks/size,
                      bytes_per_second=round(50000000*size/ticks,3),
                      pi_bytes_per_second=round(1e9*size/ns,3))
            summary[key][label]=item
            print(f"{key:7} {label:8} {ticks:12} ticks {item['ticks_per_group']:7.3f} per group "
                  f"{item['bytes_per_second']:11.3f} B/s, Pi wall {item['pi_bytes_per_second']:11.3f} B/s")
        summary[key]['original_minus_matched']=diff
    return summary


def main():
    if not __debug__:
        raise SystemExit('Enable assertions')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference',type=Path,help='31c4024 release with src/')
    parser.add_argument('--simulate',action='store_true')
    parser.add_argument('--save',type=Path)
    args=parser.parse_args()
    if args.simulate and not args.reference:
        parser.error('Supply --reference for RTL simulation')
    book=read(DATA/'measurements.json')
    with tempfile.TemporaryDirectory() as tmp:
        sets=validate(Path(tmp),book,args.reference.resolve() if args.reference else None,args.simulate)
        result=comparison(book,sets)
    if args.save:
        args.save.write_text(json.dumps(result,indent=2)+'\n')
    if (DATA/'comparison.json').exists():
        assert result==read(DATA/'comparison.json')


if __name__=='__main__':
    main()
