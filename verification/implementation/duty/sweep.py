#!/usr/bin/env python3
"""PPE-1 50 MHz post-route timing at eleven high times. Run without -O."""
from __future__ import annotations
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import argparse, csv, gzip, hashlib, json, os, re, subprocess, time, tempfile
HERE=Path(__file__).resolve().parent
REF=json.loads((HERE/'reference.json').read_text())
CORNERS=list(REF['corners'])
PDKMNT='/home/runner/.ciel/ciel/ihp-sg13/versions/'+REF['PDK']
PROJECT='/home/runner/work/ttihp-verilog-template/ttihp-verilog-template'
PDK=Path(os.environ['PDK_ROOT']).resolve()
VIEWS=[(i,c) for i in [50,45,55,46,54,47,53,48,52,49,51] for c in CORNERS]
EPS=0.000020
def sha(file):
    with file.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
def save(path,data):
    path.write_text(json.dumps(data,indent=2)+'\n')
def table(path,rows):
    with path.open('w',newline='') as f:
        w=csv.DictWriter(f,list(rows[0]),lineterminator='\n')
        w.writeheader();w.writerows(rows)

def prepare(local, dest, pdk):
    runs=local/'runs/wokwi'
    stage,=runs.glob('*-openroad-stapostpnr')
    metrics=json.loads((stage/'state_out.json').read_text())['metrics']
    net,=runs.glob('*-openroad-fillinsertion/*.nl.v')
    spef,=runs.glob('*-openroad-rcx/nom/*.nom.spef')
    hashes={str(x.relative_to(local)):sha(x) for x in (net,spef)}
    for c in CORNERS:
        for lib,h in REF['corners'][c].items():
            assert sha(pdk/Path(lib).relative_to(PDKMNT))==h,lib
        sdc=''.join(s for s in (stage/c/'resolved.sdc').open() if not s.startswith('#'))
        assert len(sdc.splitlines())==93 and hashlib.sha256(sdc.encode()).hexdigest()==REF['active_SDC'],c
        r=['set_cmd_units -time ns -capacitance pF -current mA -voltage V -resistance kOhm -distance um',
           'define_corners '+c,*('read_liberty -corner '+c+' '+k for k in REF['corners'][c]),
           'read_verilog '+PROJECT+'/'+str(net.relative_to(local)),
           'link_design tt_um_haibara_ppe1_cplus','read_sdc /duty/clock.sdc',
           'read_spef '+PROJECT+'/'+str(spef.relative_to(local))]
        actual=[]
        for l in (stage/c/'sta.log').open():
            if l.startswith('+ '):
                actual.append('read_sdc /duty/clock.sdc' if l.startswith('+ read_sdc ') else l[2:].strip())
                if l.startswith('+ read_spef '): break
        assert r==actual and all(re.fullmatch('[a-zA-Z0-9._/ -]+',x) for x in r),c
        for high,corner in VIEWS:
            if corner!=c:continue
            folder=dest/(str(high)+'-'+c)
            folder.mkdir(parents=True,exist_ok=True)
            clk='-period 20.0000'
            assert sdc.count(clk)==1
            (folder/'clock.sdc').write_text(sdc if high==50 else sdc.replace(clk,clk+f' -waveform {{0 {high/5:.4f}}}'))
            (folder/'run.tcl').write_text('\n'.join(r)+'\n'+(HERE/'checks.tcl').read_text())
    save(dest/'sources.json',dict(case='/'.join(local.parts[-2:]),sha256=hashes,reference=REF,tcl_digest=sha(HERE/'checks.tcl')))
    return metrics,net.read_text()

def replay(local,dest,pdk,item):
    high,c=item
    base=dest/(str(high)+'-'+c)
    cmd=['docker','run','--rm','--pull','never','--network','none','--read-only','--cap-drop','ALL',
         '--security-opt','no-new-privileges','--user',f'{os.getuid()}:{os.getgid()}','--cpus','1',
         '--memory','900m','--memory-swap','900m','-e','HOME=/tmp','--tmpfs','/tmp:rw,mode=1777,size=32m','-w','/tmp',
         '-v',f'{base}:/duty:ro','-v',f'{local}:{PROJECT}:ro','-v',f'{pdk}:{PDKMNT}:ro',REF['container'],'sta','-no_splash','-exit','/duty/run.tcl']
    proc=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=180)
    with gzip.open(base/'sta.log.gz','wb',compresslevel=4) as f:f.write(proc.stdout)
    log=proc.stdout.decode()
    assert not proc.returncode and 'DUTY COMPLETE' in log and 'Error:' not in log and 'Warning:' not in log,(item,log[-450:])
    print('finished',high,c,flush=True)

def main():
    if not __debug__: raise SystemExit('Run without optimization, assertions verify coverage.')
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('layout',type=Path)
    ap.add_argument('--pdk',type=Path,default=PDK)
    ap.add_argument('--out',type=Path)
    ap.add_argument('--jobs',type=int,choices=[1,2],default=2)
    ap.add_argument('--parse',action='store_true',help='Recalculate summaries from existing log.gz files and matching run inputs')
    arg=ap.parse_args()
    local=arg.layout.resolve(); pdk=arg.pdk.resolve()
    dest=(arg.out or HERE/'results'/'-'.join(local.parts[-2:])).resolve()
    assert local not in dest.parents and dest!=local and pdk not in dest.parents and dest!=pdk
    t=time.monotonic()
    if arg.parse:
        with tempfile.TemporaryDirectory(dir=dest) as tmp:
            staged=Path(tmp)
            metrics,net=prepare(local,staged,pdk)
            for src in staged.rglob('*'):
                if src.is_file():
                    assert sha(src)==sha(dest/src.relative_to(staged)),src
    else:
        metrics,net=prepare(local,dest,pdk)
        if (dest/'worst.json').is_file(): (dest/'worst.json').unlink()
        with ThreadPoolExecutor(arg.jobs) as pool:
            list(pool.map(lambda x:replay(local,dest,pdk,x),VIEWS))
    summarize(dest,net,metrics)
    print(f'checks completed in {time.monotonic()-t:.1f} s at {dest}')
MODES={'max':'setup','min':'hold'}
PAIRS={'rr':0,'rf':1,'fr':-1,'ff':0}

def getview(file,duty,net,valid_nc):
    text=gzip.open(file,'rt').read()
    assert 'DUTY COMPLETE' in text and not re.search(r'(?:Error|Warning):',text)
    waveform=re.search(r'^clk\s+(\d+\.\d+)\s+(\d+\.\d{9})\s*(\d+\.\d{9})',text,re.M)
    assert waveform and all(abs(a-b)<EPS for a,b in zip(map(float,waveform.groups()),(20.,0.,duty/5)))
    count,raw,partial=re.search(r'Found (\d+) unannotated drivers\.(.*?)Found (\d+) partially unannotated drivers\.',text,re.S).groups()
    nc=raw.split()
    assert int(partial)==0 and len(nc)==int(count) and set(nc)<=valid_nc,(file,nc,partial)
    sink={};paths={};sizes={};pulse={};electrical={}
    for line in text.splitlines():
        if line.startswith('SINK '):
            _,edge,pin,*values=line.split()
            assert len(values)==4 and pin not in sink
            sink[pin]=(edge,*map(float,values))
        elif line.startswith('SIZE '):
            _,mode,pair,n=line.split()
            sizes[mode,pair]=int(n)
            paths[mode,pair]={}
        elif line.startswith('PATH '):
            _,mode,pair,v,src,end=line.split()
            assert end not in paths[mode,pair]
            paths[mode,pair][end]=(float(v),src)
    assert len(sink)==int(re.search('^SINKS (\\d+)',text,re.M)[1])
    assert len(sizes)==10 and all(len(paths[k])==n<99999 for k,n in sizes.items())
    for m in MODES:
        allpaths=paths[m,'all']
        parts=[paths[m,pair] for pair in PAIRS]
        assert set(allpaths)==set().union(*parts)
        assert all(abs(s-min(d[k][0] for d in parts if k in d))<=EPS for k,(s,src) in allpaths.items())
    pw,rest=text.split('START PULSE')[1].split('START PERIOD')
    mp,rules=rest.split('START ELECTRICAL')
    for l in pw.splitlines():
        if l.endswith(('(MET)','(VIOLATED)')):
            pin,side,req,act,s,flag=l.split()
            side=side[1:-1]
            assert (pin,side) not in pulse and side in ('high','low')
            pulse[pin,side]=(float(s),float(req),float(act))
            assert abs(float(act)-float(req)-float(s))<EPS
    rams={k for k in sink if k.endswith('/A_CLK')}
    assert len(rams)==6 and {k for k,side in pulse if side=='high'}==set(sink)
    assert {k for k,side in pulse if side=='low'}==set(sink)-rams
    assert not mp.strip(),'Separate min_period checks now available. Review raw STA and adapt coverage.'
    for l in rules.splitlines():
        if l in ('max slew','max capacitance','max fanout'):kind=l.replace(' ','_')
        if l.endswith(('(MET)','(VIOLATED)')):
            pin,limit,value,slack,flag=l.split()
            electrical[kind+'_slack']=float(slack)
            electrical[kind+'_pin']=pin
    assert len(electrical)==6
    return paths,sink,pulse,nc,electrical

def summarize(dest,net,metrics):
    q=dict(re.findall(r'^\s*sg13\S+\s+(\S+)\s*\([^;]*?\.Q\(\\?(\S+?)\s*\)',net,re.M))
    assert len(q)>=3028
    valid_nc={n+('/X' if kind=='buf' else '/Y') for kind,n in re.findall(r'^\s*sg13cmos5l_(buf|inv)_\d+\s+(clkload\d+)\s*\(\.A\(\S+?\)\);',net,re.M)}
    def expand(pin):return q.get(pin.split('/')[0],pin)
    views=[];groups=[];outputs=[];audits=[];refs={}
    for duty,c in VIEWS:
        p,sink,pulse,nc,elec=getview(dest/(str(duty)+'-'+c)/'sta.log.gz',duty,net,valid_nc)
        x=dict(high_pct=duty,corner=c)
        row=x.copy()
        if duty==50:refs[c]=(p,sink,pulse,nc)
        base,bsk,bpw,bnc=refs[c]
        assert bsk==sink and bnc==nc and bpw.keys()==pulse.keys()
        assert all(v[1]==bpw[k][1] for k,v in pulse.items())
        dev=[];faults=0;terms=0
        delta=(duty-50)/5
        for mode,name in MODES.items():
            for pair in ['all',*PAIRS]:
                g=p[mode,pair]
                assert g.keys()==base[mode,pair].keys()
                if not g:
                    groups.append(dict(**x,check=name,group=pair,endpoints=0,slack_ns='',start='',end='',start_pin='',end_pin=''))
                    continue
                end=min(g,key=g.get)
                slack,start=g[end]
                groups.append(dict(**x,check=name,group=pair,endpoints=len(g),slack_ns=slack,start=expand(start),end=expand(end),start_pin=start,end_pin=end))
                if pair=='all':
                    row[name+'_ns']=slack
                    row[name+'_start']=expand(start)
                    row[name+'_end']=expand(end)
                    row[name+'_negative']=sum(s<0 for s,_ in g.values())
                    row[name+'_endpoints']=len(g)
                    if duty==50:
                        flow=metrics[f'timing__{name}__ws__corner:{c}']
                        assert abs(flow-slack)<1e-6,(name,flow,slack)
                    target=2 if mode=='max' else .080
                    row[name+'_below_target']=sum(s<target for s,_ in g.values())
                    if mode=='min':row['hold_lt_50ps']=sum(s<.050 for s,_ in g.values())
                    for subgroup,condition in [('recovery' if mode=='max' else 'removal',lambda pin:pin.endswith('/RESET_B')),
                                                 ('sram_'+name,lambda pin:'/A_' in pin),
                                                 ('outputs_'+name,lambda pin:'/' not in pin)]:
                        selected={k:v for k,v in g.items() if condition(k)}
                        k=min(selected,key=selected.get)
                        value,src=selected[k]
                        groups.append(dict(**x,check=name,group=subgroup,endpoints=len(selected),slack_ns=value,start=expand(src),end=expand(k),start_pin=src,end_pin=k))
                        if subgroup.startswith('outputs'):
                            assert len(selected)==24
                            for z,(u,a) in sorted(selected.items(),key=lambda kv:kv[1]):
                                outputs.append(dict(**x,check=name,slack_ns=u,start=expand(a),end=z,start_pin=a))
                else:
                    slope=PAIRS[pair]*(1 if mode=='max' else -1)
                    residuals=[abs(v[0]-base[mode,pair][z][0]-slope*delta) for z,v in g.items()]
                    dev.append(max(residuals));faults+=sum(e>EPS for e in residuals);terms+=len(residuals)
        wdev=[]
        for (pin,side),(s,req,act) in pulse.items():
            slope=(1 if side=='high' else -1)*(1 if sink[pin][0]=='rise' else -1)
            wdev.append(abs(s-bpw[pin,side][0]-slope*delta))
        for side in ('high','low','sram_high','all'):
            subset={key:v for key,v in pulse.items() if side=='all' or side==key[1] or (side=='sram_high' and key[0].endswith('/A_CLK') and key[1]=='high')}
            k=min(subset,key=subset.get)
            slack,req,act=subset[k]
            if side=='all':
                row.update(pulse_ns=slack,pulse_pin=k[0],pulse_side=k[1],pulse_required_ns=req,pulse_actual_ns=act,pulse_negative=sum(v[0]<0 for v in subset.values()))
            else:
                row[side+'_pulse_ns']=slack
                row[side+'_pulse_pin']=k[0]
                row[side+'_pulse_count']=len(subset)
        row.update(elec)
        views.append(row)
        audits.append(dict(**x,sinks=len(sink),inverted_sinks=sum(v[0]=='fall' for v in sink.values()),dummy_drivers_without_load=len(nc),
                           paths_tested=terms,pulses_tested=len(wdev),max_path_error_ps=round(max(dev)*1000,6),
                           max_pulse_error_ps=round(max(wdev)*1000,6),path_outliers=faults,pulse_outliers=sum(e>EPS for e in wdev)))
    key=lambda r:(r['high_pct'],r['corner'])
    for f,data in [('views',views),('groups',groups),('outputs',outputs),('audit',audits)]:table(dest/(f+'.csv'),sorted(data,key=key))
    def compact(items):
        result={}
        for test,labels in [('setup',['start','end']),('hold',['start','end']),('pulse',['pin','side'])]:
            worst=min(items,key=lambda r:r[test+'_ns'])
            result[test+'_ns']=worst[test+'_ns']
            result[test+'_corner']=worst['corner']
            result[test+'_duty']=worst['high_pct']
            for suffix in labels:result[test+'_'+suffix]=worst[test+'_'+suffix]
        return result
    by_duty=[dict(high_pct=h,**compact([r for r in views if r['high_pct']==h])) for h in range(45,56)]
    table(dest/'summary.csv',by_duty)
    overall=compact(views)
    bounds=compact([r for r in views if r['high_pct'] in (45,55)])
    assert all(abs(overall[k]-bounds[k])<=EPS for k in ('setup_ns','hold_ns','pulse_ns'))
    assert all(a['path_outliers']==a['pulse_outliers']==0 for a in audits)
    result=dict(**overall,views=len(views),samples_pass_targets=overall['setup_ns']>=2 and overall['hold_ns']>=.08 and overall['pulse_ns']>=0,
                max_path_error_ps=max(a['max_path_error_ps'] for a in audits),
                max_pulse_error_ps=max(a['max_pulse_error_ps'] for a in audits),
                tolerance_ps=EPS*1000,nominal_RC_only=True,low_pulse_SRAM_checks=0,independent_min_period_checks=0)
    # Only within the tested range. At fixed period, each percentage point
    # shifts the falling edge by 0.2 ns. Both half-cycle directions matter.
    limits=[]
    for test,target in [('setup',2.0),('hold',.080)]:
        for pair in PAIRS:
            slope=.2*PAIRS[pair]*(1 if test=='setup' else -1)
            source=[r for r in groups if r['group']==pair and r['check']==test and r['high_pct']==50 and r['endpoints']]
            if not source: continue
            w=min(source,key=lambda r:r['slack_ns'])
            limit=50+(target-w['slack_ns'])/slope if slope else None
            if limit is not None and not 45<=limit<=55:limit=None
            limits.append(dict(check=test,edges=pair,worst_corner=w['corner'],start=w['start'],end=w['end'],nominal_slack_ns=w['slack_ns'],
                               target_ns=target,slope_ns_per_pct=slope,
                               min_margin_ns=round(w['slack_ns']-target-5*abs(slope),6),
                               crossing_in_range_pct='' if limit is None else round(limit,6)))
    table(dest/'limits.csv',limits)
    save(dest/'worst.json',result)
    print(json.dumps(result,indent=2))

if __name__=='__main__':main()
