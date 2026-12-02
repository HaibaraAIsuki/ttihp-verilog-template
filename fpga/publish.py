#!/usr/bin/env python3
"""Publish compact auditable board results from the original local test logs."""
import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path

def sha(path):
    with path.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()

def read(path): return json.loads(path.read_text())

def dump(path,obj): path.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n')

def trace(rec):
    return [dict(t=t,chip_oe=raw&15,levels=raw>>4&15,chip_data=raw>>16&15) for t,raw in rec['trace']]

def release(root,out):
    data=[]
    for version,suite in (('v4c-qualified','pad-reference'),('v4d','qualification-repeat')):
        build=root/version
        run=build/suite
        meta=read(run/'summary.json')
        lines=(run/'tests.ndjson').read_bytes().splitlines(keepends=True)
        pairs=[(json.loads(l),hashlib.sha256(l).hexdigest()) for l in lines if b'"pad_release/' in l]
        assert pairs and all(r['ok'] for r,_ in pairs)
        data.append((version,sha(build/'board.bit'),meta['seed'],pairs))
    assert data[0][2]==data[1][2]
    stats={v:dict(bit_sha256=h,changed_data_bits_on_release=0,changed_cases=0,
                  staged_cleanup_cases=0,by_kind={}) for v,h,_,_ in data}
    cases=[]
    assert len(data[0][3])==len(data[1][3])
    for n in range(len(data[0][3])):
        row={}
        for v,_,_,pairs in data:
            r,h=pairs[n]; k=r['kind']; mask=r['mask']; val=r['value']
            assert (k,mask,val)==tuple(data[0][3][n][0][f] for f in ('kind','mask','value'))
            m=r['same_edge_raw_changes']; g=stats[v]; g['changed_data_bits_on_release']+=m.bit_count()
            g['changed_cases']+=int(bool(m)); g['staged_cleanup_cases']+=int('high_z_cleanup_clocks' in r)
            st=g['by_kind'].setdefault(k,dict(cases=0,changes=0,changed_bits=0))
            st['cases']+=1; st['changes']+=int(bool(m)); st['changed_bits']+=m.bit_count()
            tr=trace(r); i=next(i for i,s in enumerate(tr) if s['t']==r['release_cycle'])
            assert i>0 and tr[i-1]['chip_oe']&mask==mask and not tr[i]['chip_oe']&mask
            assert tr[i]['levels']&mask==val
            if v=='v4d':
                assert m==0 and r.get('high_z_cleanup_clocks',1)==1
            row[v]={'trace_row_sha256':h,'release_cycle':r['release_cycle'],'raw_change_mask':m}
            if n==0: row[v]['captured_samples']=tr
        cases.append({'kind':k,'mask':mask,'value':val,'observed':row})
    report={'same_seed':data[0][2],'pairs':len(cases),'nominal_sample_ns':20,
            'method':'The fixture pulls the released lane toward its previous driven value. Each pair has identical program, disturbance and initial level. Raw FPGA data, OE and resolved digital levels were captured on the same 50 MHz observer edge.',
            'limits':'The fixture does not measure a sub-cycle glitch, a physical output pad, analog rise time or ASIC timing. Reset/deselection uses a separate top-level OE gate.',
            'versions':stats,'cases':cases}
    dump(out/'release-comparison.json',report)
    return {k:{s:v for s,v in val.items() if s!='by_kind'} for k,val in stats.items()}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--runs',type=Path,default=Path('runs/board-campaign'))
    p.add_argument('--out',type=Path,default=Path('fpga/evidence'))
    args=p.parse_args();root=args.runs;out=args.out;out.mkdir(exist_ok=True,parents=True)
    versions={}
    summaries=[]
    epochs=[]
    for meta in sorted(root.glob('*/*/summary.json')):
        run=meta.parent;b=run.parent;key=b.name
        s=read(meta);bit=b/'board.bit'
        if not bit.is_file():continue
        if key not in versions:
            sources={path:h for h,path in [l.split(maxsplit=1) for l in (b/'sources.sha256').read_text().splitlines()]} if (b/'sources.sha256').exists() else {}
            versions[key]={'bit_sha256':sha(bit),'rtl_and_constraints':sources}
        entry={'build':key,'run':run.name,'seed':s.get('seed'),'passed':s['passed'],'failed':s['failed'],
               'start_utc':s.get('utc',s.get('started')),'finish_utc':s.get('finished_utc',s.get('stopped')),
               'raw_summary_sha256':sha(meta)}
        if (run/'tests.ndjson').exists():
            path=run/'tests.ndjson';counts=Counter();fails=[]
            for line in path.open():
                r=json.loads(line); counts[r['name'].split('/')[0]]+=1
                if not r.get('ok'):fails.append(r['name'])
            entry.update(evidence_sha256=sha(path),families=dict(sorted(counts.items())),failures=fails,
                         suite_exception=s.get('suite_exception'))
            assert sum(counts.values())==s['passed']+len(fails)
        elif (run/'epochs.ndjson').exists():
            cps=[json.loads(l) for l in (run/'epochs.ndjson').open()]
            # Ignore a checkpoint in the milliseconds before the summary is replaced.
            cps=cps[:s['epochs']]
            assert len(cps)==s['epochs']
            for point in cps:
                n=point['epoch'];f=run/f'epoch{n:04}'/'tests.ndjson'
                if point.get('evidence_sha256'):assert point['evidence_sha256']==sha(f)
                epochs.append([key,run.name,n,point['seed'],point['random'],point['start'],point['end'],
                               point['passed'],point['failed'],point.get('evidence_sha256',''),','.join(point['suites'])])
            assert s['passed']==sum(x['passed'] for x in cps) and s['failed']==sum(x['failed'] for x in cps)
            entry.update(epochs=len(cps),last_complete_epoch_utc=cps[-1]['end'] if cps else None,
                         stop_on_error=s.get('stopped_on_error',False),
                         frozen_script_manifest_sha256=sha(run/'scripts.sha256.json'),
                         fixture_status_on_exit=s.get('deselected_status_result'))
        summaries.append(entry)
    sv=read(root/'v4b-passive/survey.json');passive={k:sv[k] for k in ('bit_sha256','pin_cells','start_utc','final_status')}
    passive.update(last=sv['samples'][-1],samples=len(sv['samples']),raw_evidence_sha256=sha(root/'v4b-passive/survey.json'))
    pd=release(root,out)
    cols=['build','run','epoch','seed','random','start_utc','end_utc','passed','failed','tests_ndjson_sha256','suite_order']
    with (out/'epochs.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n');w.writerow(cols);w.writerows(epochs)
    meta={'board':'ACZ702 V2.2 / XC7Z010CLG400-1','nominal_clock_hz':50000000,
          'scope':'Volatile Zynq programmable logic. Protocol partners are digital FPGA fixtures. Only the statically input-only survey touches the two PCB I2C lines.',
          'builds':versions,'passive_survey':passive,'release_differential':pd,'campaigns':summaries,
          'checkpoints':{'file':'epochs.csv','sha256':sha(out/'epochs.csv'),'count':len(epochs)}}
    from measurements import measurements
    special=measurements(root)
    stop=root/'v4d/stop-rise-ab/tests.ndjson'
    if stop.exists():
        grouped={}
        for line in stop.open():
            r=json.loads(line);assert r['ok']
            key=(r['fixed'],r['khz'],r['nominal_hold'],r['address_nack'])
            g=grouped.setdefault(key,{'fixed':r['fixed'],'clock_khz':r['khz'],'hold_argument':r['nominal_hold'],'nack':r['address_nack'],
                                     'cases':0,'status':set(),'actual_delay':[],'free_before_terminal':[]})
            g['cases']+=1;g['status'].add(r['status'])
            if r['measured_rise_delay'] is not None:g['actual_delay'].append(r['measured_rise_delay'])
            if r['bus_free_before_terminal'] is not None:g['free_before_terminal'].append(r['bus_free_before_terminal'])
        for g in grouped.values():
            g['status']=sorted(g['status'])
            for name in ('actual_delay','free_before_terminal'):
                vals=g[name];g[name]=[min(vals),max(vals)] if vals else []
        special['i2c_stop_rise_ab']={'raw_evidence_sha256':sha(stop),'groups':list(grouped.values())}
    tdo=root/'v4d/tdo-aperture/tests.ndjson'
    if tdo.exists():
        groups={}
        for line in tdo.open():
            r=json.loads(line);assert r['ok']
            key=(r['moved'],r['filtered']);g=groups.setdefault(key,{'revised':key[0],'filter':key[1],'cases':0,'setup_clocks':r['required_setup'],
                                                                 'insufficient':0,'exact_or_longer':0})
            g['cases']+=1;long=r['physical_setup']>=g['setup_clocks'];g['exact_or_longer' if long else 'insufficient']+=1
            assert r['got']==(r['external_tdo'] if long else r['external_tdo']^255)
        special['jtag_tdo_aperture_ab']={'raw_evidence_sha256':sha(tdo),'groups':list(groups.values()),'tdo_post_rise_hold_clocks':0}
    host=[]
    for p in sorted((root/'v4d/c-host').glob('*/report.json')):
        rep=read(p);rep['sha256']={Path(f).name:d for f,d in rep.get('sha256',{}).items()}
        rep['run']=p.parent.name;rep['actual_pin_records_sha256']=sha(p.parent/'cases.ndjson');host.append(rep)
    if host:special['C99_host_runs']=host
    dump(out/'protocol-margins.json',special)
    meta['extended_evidence']={'file':'protocol-margins.json','sha256':sha(out/'protocol-margins.json')}
    active=root/'v4d/parked.json'
    if active.exists():meta['final_board_state']=read(active)
    dump(out/'board-summary.json',meta)
    print(f'Published {len(versions)} builds, {len(summaries)} campaigns and {len(epochs)} epoch checksums.')
if __name__=='__main__':main()
