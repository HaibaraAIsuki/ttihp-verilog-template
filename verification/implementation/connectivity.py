#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Audit the final DEF, independent of optimizer estimates. Run without -O."""
import argparse
from collections import Counter, defaultdict
import csv
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import re

HERE=Path(__file__).resolve().parent
INPUTS={'clk','ena','rst_n'} | {f'{p}[{i}]' for i in range(8) for p in ('ui_in','uio_in')}
OUTPUTS={f'{p}[{i}]' for i in range(8) for p in ('uo_out','uio_out','uio_oe')}


def parse(path):
    raw=path.read_text()
    assert 'UNITS DISTANCE MICRONS 1000 ;' in raw
    records=raw.split('\nCOMPONENTS ',1)[1].split('END COMPONENTS',1)[0].splitlines()
    cells={}
    for line in records[1:]:
        if not line.strip():
            continue
        t=line.split()
        assert t[0]=='-' and t[-7] in ('FIXED','PLACED')
        assert t[1] not in cells
        cells[t[1]]=(t[2].removeprefix('sg13cmos5l_'),int(t[-5]),int(t[-4]))
    assert len(cells)==int(records[0].split()[0])
    nets=raw.split('\nNETS ',1)[1].split('\nEND NETS',1)[0].split('\n    - ')
    sources={}
    loads=defaultdict(list)
    seen={}
    for item in nets[1:]:
        net,_,rest=item.partition(' ')
        conns=rest.split('+ USE',1)[0].split('+ ROUTED',1)[0]
        terms=re.findall(r'\( (\S+) (\S+) \)',conns)
        assert net not in sources and len(terms)>=2
        for c,p in terms:
            assert (c,p) not in seen
            seen[c,p]=net
            if c=='PIN':
                assert p in INPUTS|OUTPUTS
                driver=p in INPUTS
            else:
                assert c in cells
                driver=p in ('Q','X','Y','L_HI','L_LO') or p.startswith('A_DOUT[')
            if driver:
                assert net not in sources
                sources[net]=(c,p)
            elif c=='PIN' or cells[c][0]!='antennanp':
                loads[net].append((c,p))
            else:
                assert p=='A'
        assert net in sources and loads[net],net
    assert len(sources)==int(nets[0].split()[0])
    assert {p for c,p in seen if c=='PIN'}==INPUTS|OUTPUTS
    return cells,sources,seen,loads


def audit(path,release):
    cells,sources,seen,loads=parse(path)
    widths={r['name']:int(Decimal(r['w'])*1000) for r in csv.DictReader((HERE/'cells.csv').open())}
    kinds=Counter(t[0] for t in cells.values())
    ff={c for c,(kind,x,y) in cells.items() if kind.startswith('dfrbpq_')}
    ram={c for c,(kind,x,y) in cells.items() if kind.startswith('RM_')}
    assert len(ff)==(3056 if release else 3088) and len(ram)==6
    assert {c for c,p in seen if p=='RESET_B'}==ff
    assert {c for c,p in seen if p=='CLK'}==ff
    assert {c for c,p in seen if p=='A_CLK'}==ram
    fanouts=Counter(map(len,loads.values()))
    assert 1<=min(fanouts)<=max(fanouts)<=8,fanouts
    reset={seen[c,'RESET_B'] for c in ff}
    assert 'selected' in reset
    selected=sources['selected']
    assert cells[selected[0]][0].startswith('and2_') and selected[1]=='X'
    assert sum(p=='RESET_B' for c,p in loads['selected'])==2
    distribution=Counter()
    distances=[]
    for net in sorted(reset-{'selected'}):
        t,p=sources[net]
        typ,x,y=cells[t]
        assert typ=='tiehi' and p=='L_HI'
        n=len(loads[net])
        assert 1<=n<=3
        distribution[n]+=1
        for c,p in loads[net]:
            assert c in ff and p=='RESET_B'
            k,u,v=cells[c]
            distance=abs(u+widths[k]//2-x-widths[typ]//2)+abs(y-v)
            distances.append(distance)
            assert distance<=24000,(net,c,distance)
    assert len(distances)==len(ff)-2
    # No generated clock or gated clock in this design. Count inverters too.
    trees=set()
    depth=Counter()
    polarity=Counter()
    for sink in sorted(ff|ram):
        net=seen[sink,'A_CLK' if sink in ram else 'CLK']
        nodes=set()
        inversions=0
        while sources[net]!=('PIN','clk'):
            c,p=sources[net]
            k=cells[c][0]
            assert c not in nodes
            nodes.add(c)
            assert (p=='X' and k.startswith('buf_')) or (p=='Y' and k.startswith('inv_')),(net,k)
            inversions+=int(k.startswith('inv_'))
            net=seen[c,'A']
        trees.update(nodes)
        depth[len(nodes)]+=1
        edge='falling' if inversions%2 else 'rising'
        if sink in ram:
            assert edge=='rising'
        polarity[edge]+=1
    assert polarity['falling']==24
    return dict(def_sha256=sha256(path.read_bytes()).hexdigest(),components=len(cells),signal_nets=len(sources),
                inputs=len(INPUTS),outputs=len(OUTPUTS),rams=len(ram),flip_flops=len(ff),
                reset_ties_by_loads=dict(distribution),tied_reset_sinks=len(distances),
                longest_reset_manhattan_um=max(distances)/1000,asynchronous_reset_sinks=2,
                functional_fanout_histogram=dict(fanouts),functional_max_fanout=max(fanouts),
                protection_diodes=kinds['antennanp'],clock_buffer_or_inverter_count=len(trees),
                clock_depth_histogram=dict(depth),clock_sinks=dict(polarity),
                delay_cells=sum(n for k,n in kinds.items() if k.startswith('dly')),
                buffers_including_clock_and_loads=sum(n for k,n in kinds.items() if k.startswith('buf_')))


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Assertions required')
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('definition',type=Path)
    ap.add_argument('--release',action='store_true',help='use the 2+2 state count')
    args=ap.parse_args()
    print(json.dumps(audit(args.definition,args.release),indent=2,sort_keys=True))
