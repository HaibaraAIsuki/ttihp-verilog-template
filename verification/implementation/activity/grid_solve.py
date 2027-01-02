#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Solve the exported supply network and compare each pin with the PDNSim delta."""
import argparse
import csv
import math
from pathlib import Path
import statistics
import sys

import numpy as np
import scipy
import scipy.sparse as sp
from scipy.sparse.linalg import splu

sys.path.insert(0,str(Path(__file__).resolve().parent))
from grid import MODEL, RAILS, VOLTS, HERE, json, read, powers, sha


class Network:
    """One DC solve per rail, with voltage sources eliminated as Dirichlet nodes."""
    def __init__(self,path,volts):
        self.ids={}
        drivers=set()
        starts,ends,values=[],[],[]
        self.background={}
        def index(name):
            return self.ids.setdefault(name,len(self.ids))
        with path.open() as f:
            for line in f:
                if line.startswith('R'):
                    _,a,b,res=line.split()
                    assert res.startswith('R=') and float(res[2:])>0
                    starts.append(index(a))
                    ends.append(index(b))
                    values.append(1/float(res[2:]))
                elif line.startswith('V'):
                    _,a,b,dc,v=line.split()
                    assert b=='0' and dc=='DC' and float(v)==volts
                    drivers.add(index(a))
                elif line.startswith('I'):
                    # These are default currents, even with zero explicit load.
                    # Only use them to test the reference solve.
                    _,a,b,dc,i=line.split()
                    assert a.startswith('ITermNode_') and b=='0' and dc=='DC'
                    key=index(a)
                    self.background[key]=self.background.get(key,0.)+abs(float(i))
                else:
                    assert not line.strip() or line.startswith(('*','.')),line
        n=len(self.ids)
        self.sources=np.array(sorted(drivers))
        assert len(self.sources)>100 and len(self.background)>10000 and n>100000
        self.nodes=np.where(~np.isin(np.arange(n),self.sources))[0]
        assert n==len(self.nodes)+len(self.sources)
        self.edges=len(values)
        graph=sp.coo_matrix((values,(starts,ends)),shape=(n,n)).tocsr()
        del starts,ends,values
        graph+=graph.T
        self.matrix=(sp.diags(graph.sum(axis=1).A1)-graph).tocsc()
        small=self.matrix[self.nodes][:,self.nodes]
        self.factor=splu(small,permc_spec='MMD_AT_PLUS_A',
                         diag_pivot_thresh=0.,options=dict(SymmetricMode=True))

    def solve(self,loads):
        loss=np.zeros(len(self.ids))
        loss[self.nodes]=self.factor.solve(loads[self.nodes])
        currents=self.matrix@loss
        residual=float(np.max(np.abs((currents-loads)[self.nodes])))
        total=math.fsum(loads)
        supplied=-math.fsum(currents[self.sources])
        assert residual<1e-11 and abs(total-supplied)<1e-10
        assert np.isfinite(loss).all() and min(loss)>=-1e-12
        return loss,dict(demand_A=total,source_A=supplied,kcl_A=residual,
                         node_max_V=float(max(loss)),node_avg_V=float(np.mean(loss)))


def read_pins(path):
    with path.open(newline='') as f:
        rows=csv.reader(f)
        assert next(rows)==['Instance','Terminal','Layer','X location','Y location','Voltage']
        for name,term,layer,x,y,value in rows:
            yield (name,term,layer,x,y),float(value)


def compare(zero,out,raw,base,power,rail):
    supply=raw['supply_V']
    vp=rail=='VPWR'
    source=supply if vp else 0.
    path=zero/(rail+'.spice')
    assert sha(path)==base['rails'][rail]['spice']
    net=Network(path,source)
    loads=np.zeros(len(net.ids))
    background=loads.copy()
    for i,current in net.background.items():
        background[i]=current
    pins=[]
    terms={}
    names=set()
    for (point,voltage),(other,static) in zip(read_pins(out/(rail+'.csv')),
                                              read_pins(zero/(rail+'.csv')),strict=True):
        assert point==other
        name,term,layer,x,y=point
        assert term in (('VDD','VDD!','VDDARRAY!') if vp else ('VSS','VSS!'))
        assert term not in terms.setdefault(name,set())
        terms[name].add(term)
        node='ITermNode_'+layer+'_'+str(round(float(x)*1000))+'_'+str(round(float(y)*1000))
        i=net.ids[node]
        names.add(i)
        share=2 if term in ('VDD!','VDDARRAY!') else 1
        loads[i]+=power[name]/supply/share
        delta=static-voltage if vp else voltage-static
        assert delta>=0
        pins.append((i,point,delta,abs(source-static)))
    assert terms.keys()==power.keys()
    memories={n for n,k in terms.items() if any(t.endswith('!') for t in k)}
    assert len(memories)==6
    assert all(terms[n]==({'VDD!','VDDARRAY!'} if vp else {'VSS!'}) for n in memories)
    assert all(terms[n]==({'VDD'} if vp else {'VSS'}) for n in terms.keys()-memories)
    loss,rec=net.solve(loads)
    ref,bg=net.solve(background)
    assert abs(rec['demand_A']*supply-raw['total_W'])<1e-13
    err=max(float(abs(loss[i]-delta)) for i,_,delta,_ in pins)
    bg_err=max(float(abs(ref[i]-value)) for i,_,_,value in pins)
    # Two six-decimal voltages contribute up to 1 uV. Allow 1 nV for
    # the resistor export and floating-point solver. The separate zero
    # control uses the deck's currents rounded to four significant digits.
    assert err<=1.001e-6,(err,rail)
    assert bg_err<=.501e-6+5.01e-4*bg['node_max_V'],(bg_err,rail)
    # Sensitivity check. The loaded and unloaded pin results must differ.
    omitted=max(delta for _,_,delta,_ in pins)
    assert omitted>1e-5
    maxima={}
    for i,(name,term,layer,x,y),_,_ in pins:
        entry=(float(loss[i]),term,layer,float(x),float(y))
        if name not in maxima or maxima[name][0]<entry[0]:
            maxima[name]=entry
    rec.update(nodes=len(net.ids),resistors=net.edges,sources=len(net.sources),
               terminals=len(pins),duplicates=len(pins)-len(names),background=bg,
               delta_error_V=err,background_error_V=bg_err,omitted_error_V=omitted,
               terminal_max_V=max(v[0] for v in maxima.values()))
    return rec,maxima,memories


def verify(folder):
    r=read(folder/'raw.json')
    assert r['model']==sha(MODEL) and r['script']==sha(HERE/'grid.py')
    assert r['log']==sha(folder/'grid.log') and r['tcl']==sha(folder/'grid.tcl')
    for net in RAILS:
        rail=r['rails'][net]
        assert sha(folder/(net+'.csv'))==rail['csv']
        assert float(format(rail['reverse32_W'],'.2e'))==rail['printed_W'],(folder,net,rail)
    assert r['rails']['VPWR']['printed_W']==r['rails']['VGND']['printed_W']
    return r


def run(case,root,out):
    raw=verify(out)
    side=raw['scene'].split('_')[1]
    assert raw['supply_V']==VOLTS[side]
    zero=root/('zero-'+side)
    base=verify(zero)
    assert base['load_factor']==base['total_W']==0
    for field in ('scene','supply_V','odb','instances','script','model'):
        assert raw[field]==base[field]
    assert raw['source']==sha(case/(side+'.json'))
    data,power,clipped=powers(case,side)
    assert raw['scene']==data['corner'] and raw['clipped_W']==clipped
    factor=raw['load_factor']
    assert factor in (1,2) and raw['total_W']==factor*math.fsum(power.values())
    loads={n:v*factor for n,v in power.items()}
    with (out/'grid.tcl').open() as f:
        lines=[s.split() for s in f if s.startswith('set_pdnsim_inst_power ')]
    assert len(lines)==len(loads)
    for line,(name,w) in zip(lines,loads.items(),strict=True):
        assert line==['set_pdnsim_inst_power','-inst','{'+name+'}','-power',format(w,'.12g'),'-corner',raw['scene']]
    del lines
    pos,plus,macros=compare(zero,out,raw,base,loads,'VPWR')
    neg,minus,other=compare(zero,out,raw,base,loads,'VGND')
    assert macros==other
    combined={n:plus[n][0]+minus[n][0] for n in power}
    worst=max(combined,key=combined.get)
    powered=max((k for k in combined if loads[k]>0),key=combined.get)
    result=dict(raw=raw,zero=base,solver=sha(Path(__file__)),numpy=np.__version__,scipy=scipy.__version__,
                rails=dict(VPWR=pos,VGND=neg),median_loss_V=statistics.median(combined.values()),
                p99_loss_V=sorted(combined.values())[math.ceil(.99*len(combined))-1],
                powered_loss_V=combined[powered],powered_instance=powered,
                worst_loss_V=combined[worst],instance=worst,VPWR=plus[worst],VGND=minus[worst],
                memories_V={n:combined[n] for n in sorted(macros)})
    (out/'summary.json').write_text(json.dumps(result,indent=2)+'\n')
    print('PASS',out.name,round(raw['total_W']*1000,5),'mW',round(1000*combined[worst],6),
          'mV',round(1.e6*max(pos['delta_error_V'],neg['delta_error_V']),6),'uV residual',worst,flush=True)


if __name__=='__main__':
    if not __debug__:
        sys.exit('Enable assertions.')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('activity',type=Path)
    p.add_argument('loaded',type=Path)
    args=p.parse_args()
    run(args.activity,args.loaded.parent,args.loaded)
