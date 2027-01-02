#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Translate post-route SDF into an inertial propagation screen for Icarus.

Every receiver gets the corresponding rise and fall interconnect delays.
Parallel and conditional paths use an envelope for each output polarity.
There are no timing checks. Keep generated files outside the RTL tree.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
from decimal import Decimal

TOP='tt_um_haibara_ppe1_cplus'


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def save(p,results):
    p.write_text(json.dumps(results,indent=2)+'\n')



MOD=re.compile(r'(?m)^ (sg13cmos5l_\w+|RM_IHPSG13_\w+) (\S+) +\(([^;]*)\);')
ARG=re.compile(r'\.(\w+)\(([^()]*)\)')
def key(s):return s.strip().replace('\\','')
def ps(s,i):
    a=s.split(':')
    assert len(a)==3 and a[i]!='',a
    v=Decimal(a[i])*1000
    assert v==int(v) and v>=0
    return int(v)
def gen(final,folder,side,expected):
    # Use both min fast and max slow corner propagation as targeted stress cases.
    assert side in ('fast','slow','typ')
    folder.mkdir(exist_ok=False,parents=True)
    sdf,=(final/'sdf').glob('nom_'+side+'*/*.sdf')
    net,=(final/'nl').glob('*.nl.v')
    s=sdf.read_text()
    assert '(TIMESCALE 1ns)' in s and '(DIVIDER .)' in s and '(DESIGN "'+TOP+'")' in s
    assert '(INCREMENT' not in s
    arcs={};wires={};types={};report=Counter()
    idx=['fast','typ','slow'].index(side)
    pick=(min if side=='fast' else max)
    triplet=r' \(([^()]*)\)(?: \(([^()]*)\))?\)'
    chunks=s.split('\n (CELL\n')
    for a,b,r,f in re.findall(r'\(INTERCONNECT (\S+) (\S+)'+triplet,chunks[1]):
        r=ps(r,idx);f=ps(f,idx) if f else r
        assert key(b) not in wires
        wires[key(b)]=(key(a),(r,f))
    assert len(wires)==s.count('(INTERCONNECT ')
    for z in chunks[2:]:
        t,inst=re.search(r'\(CELLTYPE "([^"]*)"\)\s*\(INSTANCE (\S+)\)',z).groups()
        inst=key(inst);assert inst not in types;types[inst]=t
        for pin,out,r,f in re.findall(r'\(IOPATH (\S+) (\S+)'+triplet,z):
            if pin=='RESET_B':
                assert t in ('sg13cmos5l_dfrbpq_1','sg13cmos5l_dfrbpq_2') and out=='Q' and not r and ps(f,idx)==0
                report['ff_reset_arcs_excluded']+=1
                continue
            report['cell_arcs']+=1
            r=ps(r,idx);f=ps(f,idx) if f else r
            o=inst+'.'+out
            if o in arcs:
                before=arcs[o];arcs[o]=pick(r,before[0]),pick(f,before[1])
            else:arcs[o]=(r,f)
    assert report['ff_reset_arcs_excluded']==expected
    assert s.count('(IOPATH ')==report['ff_reset_arcs_excluded']+report['cell_arcs']
    report['conditions_reduced_to_output_envelope']=s.count('(COND ')
    report['sink_delays']=len(wires)
    source=net.read_text()
    assert 'assign ' not in source and '__delay_' not in source
    drivers={};loads={}
    inputports=['clk','ena','rst_n']+[f'{k}[{i}]' for k in ['ui_in','uio_in'] for i in range(8)]
    outputports=[f'{k}[{i}]' for k in ['uio_oe','uio_out','uo_out'] for i in range(8)]
    for t in inputports:drivers[t]=t
    for t in outputports:loads[t]=t
    data={};lines=[]
    def encode(q):return '{'+', '.join(e+' ' for e in q)+'}' if len(q)>1 else q[0]+' '
    def pinlist(v):
        h=v.strip()
        if not h:return []
        if h.startswith('{'): assert h.endswith('}');h=h[1:-1]
        a=[x.strip() for x in h.split(',')]
        assert all(re.fullmatch(r'\S+',x) for x in a)
        return a
    for t,label,ports in MOD.findall(source):
        k=key(label)
        assert k not in data
        if k in types:assert types[k]==t,(k,t,types[k])
        data[k]=[]
        assert not re.sub(r'[\s,]','',ARG.sub('',ports))
        for p,v in ARG.findall(ports):
            out=p in ['X','Y','Q','A_DOUT','L_HI','L_LO']
            a=pinlist(v)
            for j,netname in enumerate(a):
                endpoint=k+'.'+p+('['+str(len(a)-j-1)+']' if len(a)>1 else '')
                if out:
                    assert key(netname) not in drivers, (endpoint,drivers.get(key(netname)))
                    drivers[key(netname)]=endpoint
                else:
                    assert endpoint not in loads;loads[endpoint]=key(netname)
            data[k].append((p,a,out))
    assert set(types)<=set(data)
    assert set(wires)==set(loads),(len(wires),len(loads),sorted(set(wires)-set(loads))[:5],sorted(set(loads)-set(wires))[:5])
    for pin,n in loads.items():
        assert n in drivers and drivers[n]==wires[pin][0],(pin,n,drivers.get(n),wires[pin])
    report['validated_sdf_driver_sink_pairs']=len(loads)
    for k in types:
        if not re.fullmatch(r'clkload[0-9]+',k):continue
        assert [(p,o) for p,a,o in data[k]]==[('A',False)]
        assert types[k].startswith(('sg13cmos5l_buf_','sg13cmos5l_inv_'))
        port=k+('.X' if 'buf_' in types[k] else '.Y')
        assert port not in set(drivers.values())
        arcs.pop(port)
        report['open_cts_outputs']+=1
    report['output_delays']=len(arcs)
    report['instances']=len(data)
    def delay(a,value,output):
        assert len(value)==2
        if value==(0,0):
            report['zero_combined_delays']+=1
            return a
        alias='__delay_'+str(len(lines))
        new,old=(a,alias) if output else (alias,a)
        t='#('+','.join(f'{v/1000:.3f}' for v in value)+')'
        lines.append(' wire '+alias+'; assign '+t+' '+new+' = '+old+' ;\n')
        return alias
    def place(m):
        t,inst,original=m.groups()
        k=key(inst)
        ports=[]
        for p,nets,out in data.pop(k):
            nxt=[]
            for j,n in enumerate(nets):
                at=k+'.'+p+('['+str(len(nets)-j-1)+']' if len(nets)>1 else '')
                if out:
                    if at in arcs:pair=arcs.pop(at)
                    else:
                        assert p in ['L_HI','L_LO'] or k.startswith('clkload'),(k,t,p)
                        report['constant_or_dummy_outputs']+=1
                        pair=0,0
                    if key(n) in outputports:
                        val=wires.pop(key(n))[1]
                        # Preserve the output receiver delay separately even on a primary port.
                        n=delay(n,val,True)
                        report['ports_checked']+=1
                else:pair=wires.pop(at)[1]
                nxt.append(delay(n,pair,out))
            ports.append('.'+p+'('+(encode(nxt) if nxt else '')+')')
        return ' '+t+' '+inst+' ('+', '.join(ports)+');'
    body=MOD.sub(place,source)
    assert not arcs and not wires and not data,(len(arcs),len(wires),len(data),list(arcs)[:5])
    assert report['ports_checked']==24
    first=MOD.search(body)
    assert first and len(MOD.findall(body))==report['instances']
    body='\x60timescale 1ns/1ps\n'+body[:first.start()]+''.join(lines)+body[first.start():]
    target=folder/'probe.v';target.write_text(body)
    summary=dict(side=side,netlist=sha(net),sdf=sha(sdf),probe=sha(target),timescale_ps=1,nonzero_delay_assignments=len(lines),**report)
    save(folder/'translation.json',summary)
    print(side,len(lines),report,flush=True)


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Enable assertions')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('final',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('corner',choices=['slow','typ','fast'])
    parser.add_argument('--release',action='store_true',help='check the archived 2+2 SDF instead')
    args=parser.parse_args()
    gen(args.final,args.output,args.corner,3056 if args.release else 3088)
