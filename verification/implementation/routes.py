#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check the final signal route directly from DEF centerlines and via locations.
The count includes clock routing. It excludes SPECIALNETS and RECT patches.
Bin results are wire length, not a process metal-density measurement.
"""
from collections import Counter,defaultdict
import argparse,csv,hashlib,json,re
from pathlib import Path
W,H=1724160,710640

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def csvio(p,rows):
    with p.open('w') as f:
        w=csv.DictWriter(f,list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)

pattern=re.compile(r'^(?:NEW|\+ ROUTED) (Metal[1-4]) \( (\d+) (\d+)(?: \d+)? \) (?:\( (\d+|\*) (\d+|\*)(?: \d+)? \)|(Via\d+\w+)|RECT \( -?\d+ -?\d+ -?\d+ -?\d+ \))$')
def inspect(root,dest):
    f,=root.glob('def/*.def')
    dest.mkdir(parents=True)
    area=100000
    total=Counter();via=Counter();rects=Counter();types=Counter();uncovered=[]
    bx,by=W//area,H//area
    def cell(x,y):return min(x//area,bx-1),min(y//area,by-1)
    grid=defaultdict(Counter);raw=f.read_text().split('\nNETS ',1)[1].split('\nEND NETS',1)[0]
    nets=raw.split('\n    - ')[1:];assert len(nets)==int(raw.split()[0])
    for body in nets:
        name=body.split(' ',1)[0];usage=re.search(r'\+ USE (\w+)',body)[1]
        assert usage in ['SIGNAL','CLOCK']
        if '+ ROUTED' not in body:uncovered.append((name,body[:130]))
        for line in body.splitlines():
            if not ('NEW ' in line or 'ROUTED ' in line):continue
            line=line.strip().removesuffix(' ;').rstrip()
            m=pattern.match(line);assert m,(name,line)
            layer,x,y,xx,yy,v=m.groups()
            x=int(x);y=int(y);idx,idy=cell(x,y)
            if v:
                via[v]+=1;grid[idx,idy]['vias']+=1;continue
            if xx is None:
                rects[layer]+=1;grid[idx,idy]['patches']+=1;continue
            u=x if xx=='*' else int(xx)
            z=y if yy=='*' else int(yy)
            assert x==u or y==z
            length=abs(u-x)+abs(z-y)
            total[layer]+=length;types[usage]+=length
            if length==0:continue
            a,b=(x,u) if x!=u else (y,z)
            if a>b:a,b=b,a
            while a<b:
                end=min(b,(a//area+1)*area)
                i,j=cell(a,y) if x!=u else cell(x,a)
                grid[i,j][layer]+=end-a;grid[i,j]['all']+=end-a
                a=end
    bins=[]
    for (i,j),r in sorted(grid.items()):
        w=W-i*area if i==bx-1 else area;h=H-j*area if j==by-1 else area
        bins.append(dict(x=i*100,y=j*100,w=w/1000,h=h/1000,length_um=r['all']/1000,vias=r['vias'],wire_um_per_um2=1000*r['all']/(w*h),via_per_um2=r['vias']*1e6/(w*h),patches=r['patches'],**{k+'_um':r[k]/1000 for k in sorted(total)}))
    assert sum(v['vias'] for v in bins)==sum(via.values())
    assert sum(round(v['length_um']*1000) for v in bins)==sum(total.values())
    csvio(dest/'bins.csv',bins)
    res=dict(source=sha(f),nets=len(nets),without_route=uncovered,
        length_um=sum(total.values())/1000,by_layer_um={k:v/1000 for k,v in total.items()},by_type_um={k:v/1000 for k,v in types.items()},
        vias=sum(via.values()),via_types=via,patches=rects,peak_length=max(bins,key=lambda r:r['wire_um_per_um2']),peak_via=max(bins,key=lambda r:r['via_per_um2']))
    m=json.loads((root/'metrics.json').read_text())
    assert m['route__net']==len(nets) and not uncovered
    assert m['route__vias']==res['vias']
    assert abs(m['route__wirelength']-res['length_um'])<2
    for key in ('route__vias','route__vias__singlecut','route__vias__multicut','route__wirelength','route__wirelength__max'):
        res[key]=m[key]
    assert m['route__vias__singlecut']+m['route__vias__multicut']==m['route__vias']
    (dest/'wires.json').write_text(json.dumps(res,indent=2)+'\n')
    print('PASS',len(nets),'nets',res['length_um'],'um',res['vias'],'vias',flush=True)


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Enable assertions.')
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('final',type=Path)
    a.add_argument('output',type=Path)
    p=a.parse_args()
    inspect(p.final,p.output)
