#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Trace both sampler stages and re-time the 42 non-clock I/O paths and propagated clocks."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import gzip
import math
from pathlib import Path
import re
import sys

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE/'duty')]
from connectivity import parse,INPUTS,OUTPUTS
import sweep


def inspect(d,netlist,release):
    cells,driver,seen,loads=parse(d)
    ff={k:p.replace('\\','') for (k,pin),p in seen.items() if pin=='Q'}
    expected=dict(re.findall(r'sg13cmos5l_dfrbpq_[12]\s+(\S+)\s*\([^;]*?\.Q\(\s*\\?([^ )]+)',netlist))
    assert ff==expected and len(ff)==(3056 if release else 3088)
    names={p:k for k,p in ff.items()}
    assert len(ff)==len(names)
    pairs={}
    for p,last in sorted(names.items()):
        if p!='ready' and '.synchronized' not in p:
            continue
        cur=last
        via=[]
        while True:
            term=(cur,'D' if cur==last else 'A')
            net=seen[term]
            assert loads[net]==[term],net
            src,pin=driver[net]
            if src in ff:
                break
            assert cells[src][0].startswith(('buf_','dlygate')) and pin=='X' and src not in via
            via.append(src)
            cur=src
        wanted='release_pipe[0]' if p=='ready' else p.replace('synchronized','first')
        assert pin=='Q' and wanted==ff[src]
        assert all(re.fullmatch(r'_[0-9]+_',s) for s in (src,last))
        x,y=cells[last][1:]
        u,v=cells[src][1:]
        pairs[src,last]=dict(signal=p,first=src,second=last,intermediate=' '.join(reversed(via)),
                             distance_um=(abs(x-u)+abs(y-v))/1000)
    assert len(pairs)==17 and len({a for a,b in pairs})==17
    clocks={k.replace(chr(92)+'[','[').replace(chr(92)+']',']')+'/'+p for k,p in seen if p in ('CLK','A_CLK')}
    assert len(clocks)==len(ff)+6
    return pairs,clocks


def view(path,high,corner,pairs,clocks):
    with gzip.open(path,'rt') as f:
        text=f.read()
    assert 'DUTY COMPLETE' in text and 'black box' not in text.lower()
    ports=[]
    sync=[]
    clock={}
    for row in text.splitlines():
        if row.startswith('PORT '):
            _,label,direction,side,val,a,b=row.split()
            assert val!='none' and math.isfinite(float(val)) and float(val)>=0
            assert label in (INPUTS-{'clk'} if direction=='input' else OUTPUTS)
            assert label==(a if direction=='input' else b)
            ports.append(dict(signal=label,direction=direction,start=a,end=b,check=side,slack_ns=float(val),
                              corner=corner,high_pct=high))
        elif row.startswith('SYNC '):
            _,a,b,side,val=row.split()
            assert math.isfinite(float(val)) and float(val)>=0
            sync.append(dict(**pairs[a,b],corner=corner,high_pct=high,check=side,slack_ns=float(val)))
        elif row.startswith('SINK '):
            _,key,*values=row.split()
            assert len(values)==6 and key not in clock
            data=list(map(float,values))
            assert all(math.isfinite(v) and 0<v<20 for v in data)
            clock[key]=data
    assert len(ports)==84 and {(v['signal'],v['check']) for v in ports}=={
        (k,c) for k in (INPUTS|OUTPUTS)-{'clk'} for c in ('min','max')}
    assert len(sync)==34 and {(v['first'],v['second'],v['check']) for v in sync}=={
        (a,b,c) for a,b in pairs for c in ('min','max')}
    assert set(clock)==clocks
    return ports,sync,dict(corner=corner,high_pct=high,sinks=len(clock),
                           max_slew_ns=max(max(v[-2:]) for v in clock.values()))


def main():
    if not __debug__:
        sys.exit('Enable assertions')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('layout',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--release',action='store_true')
    p.add_argument('--jobs',type=int,choices=(1,2,3),default=2)
    a=p.parse_args()
    local=a.layout.resolve()
    dest=a.output.resolve()
    assert local!=dest and local not in dest.parents and sweep.PDK not in dest.parents
    dest.mkdir(parents=True)
    metrics,nl=sweep.prepare(local,dest,sweep.PDK)
    d,=local.glob('runs/wokwi/final/def/*.def')
    pairs,clocks=inspect(d,nl,a.release)
    body='set pairs {'+' '.join(x+' '+y for x,y in pairs)+'}\nset expected_count '+str(len(clocks))+'\n'
    body+=(HERE/'ports.tcl').read_text()
    def run(item):
        h,c=item
        f=dest/f'{h}-{c}'
        tcl=f/'run.tcl'
        header=tcl.read_text().split('set sta_report_default_digits')[0]
        assert 'read_spef' in header
        tcl.write_text(header+'set sta_report_default_digits 9\n'+body)
        sweep.replay(local,dest,sweep.PDK,item)
        return view(f/'sta.log.gz',h,c,pairs,clocks)
    with ThreadPoolExecutor(a.jobs) as pool:
        trials=list(pool.map(run,[(h,c) for h in [45,50,55] for c in sweep.CORNERS]))
    ports=[r for v in trials for r in v[0]]
    links=[r for v in trials for r in v[1]]
    stats=[v[2] for v in trials]
    assert len(ports)==756 and len(links)==306 and len(stats)==9
    sweep.table(dest/'ports.csv',ports)
    sweep.table(dest/'links.csv',links)
    sweep.table(dest/'clock.csv',stats)
    summary=dict(definition=sweep.sha(d),queries=sweep.sha(HERE/'ports.tcl'),clocks=len(clocks),
                 max_clock_slew_ns=max(v['max_slew_ns'] for v in stats),
                 pairs=len(pairs),max_origin_distance_um=max(v['distance_um'] for v in links),
                 setup_ports=378,hold_ports=378,sync_checks=len(links))
    for check,name in [('min','hold'),('max','setup')]:
        for kind,rows in [('input',[v for v in ports if v['direction']=='input']),
                          ('output',[v for v in ports if v['direction']=='output']),('sync',links)]:
            worst=min((r for r in rows if r['check']==check),key=lambda v:v['slack_ns'])
            summary[kind+'_'+name]=worst
            print(kind,name,worst['slack_ns'],worst['signal'])
    sweep.save(dest/'summary.json',summary)


if __name__=='__main__':
    main()
