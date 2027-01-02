#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Compare stable four-state values of all B601 state inputs and public outputs.

The Verilog reader only accepts the flat netlist grammar used here. Every
cell, pin and net is cross-checked against DEF. Generate combinational truth
tables with the IHP functional models under Icarus. The two circuits share
one exact expression dictionary. Failure to find a structural match would
require investigation. This check says nothing about event ordering, analog
effects or timing. It does not replace post-route STA or a timing simulation.
"""
import argparse, functools, hashlib, itertools, json, re, subprocess, tempfile
from pathlib import Path

TOP='tt_um_haibara_ppe1_cplus'
DFF={'sg13cmos5l_dfrbpq_1','sg13cmos5l_dfrbpq_2'}
MEM=r'RM_IHPSG13_1P_(?:256x16|512x32|1024x32)_c2_bm_bist'
OUT={'X','Y','L_LO','L_HI'}
IN=['clk','ena','rst_n','ui_in','uio_in']
OUTS=['uio_oe','uio_out','uo_out']
BLOCK=re.compile(r'^ (sg13cmos5l_\w+|RM_IHPSG13_\w+) (\S+) +\(([^;]*)\);$',re.M)

def digest(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()

def clean(name):
    return name.replace('\\','').strip()

def read_netlist(nl):
    text=nl.read_text()
    ports=IN+OUTS
    header=('module '+TOP+' ('+', '.join(ports)+'); '+
            ' '.join(('input ' if p in IN else 'output ')+('' if p in IN[:3] else '[7:0] ')+p+';' for p in ports))
    header=''.join(header.split())
    rest=BLOCK.sub('',text)
    raw_wires=re.findall(r'^ wire (\S+) *;$',rest,re.M)
    rest=re.sub(r'^ wire (\S+) *;$','',rest,flags=re.M)
    assert ''.join(rest.split())==header+'endmodule',rest[:750]
    wires={clean(k) for k in raw_wires}
    assert len(wires)==len(raw_wires)
    cells={};pins={};directions={}
    for p in ports:
        for bit in ([p] if p in IN[:3] else [f'{p}[{n}]' for n in range(8)]):
            assert bit not in wires
            pins['PIN',bit]=bit
            directions[bit]=(p in IN)
    assert sum(directions.values())==19 and len(pins)==43
    for kind,raw,body in BLOCK.findall(text):
        cell=clean(raw)
        assert cell not in cells and cell!='PIN'
        cells[cell]=kind
        found=re.findall(r'\.(\w+)\(([^()]*)\)',body)
        assert len(found)==len(dict(found))
        assert not re.sub(r'[\s,]','',re.sub(r'\.\w+\([^()]*\)','',body))
        for port,expr in found:
            v=expr.strip()
            if v.startswith('{'):
                assert re.fullmatch(MEM,kind) and v.endswith('}')
                group=[clean(x) for x in v[1:-1].split(',')]
                assert len(group)>1
                pairs=[(f'{port}[{i}]',net) for i,net in enumerate(reversed(group))]
            else:pairs=[(port,clean(v))]
            for pin,net in pairs:
                assert (cell,pin) not in pins and (net in wires or net in directions),(cell,pin,net)
                pins[cell,pin]=net
    assert set(pins.values())==wires|directions.keys()
    return cells,pins,directions

def check_layout(d,cells,pins):
    t=d.read_text()
    comp=t.split('\nCOMPONENTS ',1)[1].split('\nEND COMPONENTS',1)[0]
    inst={clean(k):v for k,v in re.findall(r'^    - (\S+) (\S+) ',comp,re.M)}
    assert int(comp.split()[0])==len(inst) and cells==inst
    body=t.split('\nNETS ',1)[1].split('\nEND NETS',1)[0]
    seen=set();terminals={}
    for net in body.split('\n    - ')[1:]:
        name=clean(net.split(' ',1)[0])
        assert name not in seen
        seen.add(name)
        for c,p in re.findall(r'\( (\S+) (\S+) \)',net.split('+ USE')[0]):
            key=(clean(c),clean(p))
            assert key not in terminals
            terminals[key]=name
    assert len(seen)==int(body.split()[0])
    if pins!=terminals:
        diff=[(k,v,terminals.get(k)) for k,v in pins.items() if terminals.get(k)!=v]
        raise AssertionError((len(terminals),len(pins),len(diff),diff[:4]))
    return len(seen)

def build(folder,types):
    nl,=(folder/'nl' if (folder/'nl').is_dir() else folder).glob('*.nl.v')
    d,=(folder/'def' if (folder/'def').is_dir() else folder).glob('*.def')
    cells,pins,dirs=read_netlist(nl)
    count=check_layout(d,cells,pins)
    detail=dict(netlist_sha256=digest(nl),def_sha256=digest(d),instances=len(cells),
                nets=count,connected_pin_bits=len(pins))
    groups={c:{} for c in cells}
    drivers={};ends={};state={};simple={}
    for (c,p),n in pins.items():
        if c=='PIN':
            if dirs[p]:drivers[n]=('source',c,p)
            else:ends[c,p]=n
        else:groups[c][p]=n
    for c,k in cells.items():
        ports=groups[c]
        if k in DFF or re.fullmatch(MEM,k):
            state[c]=(k,tuple(sorted(ports)))
            for p,n in ports.items():
                if p=='Q' or p.startswith('A_DOUT['):
                    assert n not in drivers
                    drivers[n]=('source',c,p)
                else:ends[c,p]=n
        elif k.startswith(('sg13cmos5l_fill_','sg13cmos5l_decap_')):
            assert not ports
        elif k=='sg13cmos5l_antennanp' or re.fullmatch('clkload[0-9]+',c):
            assert set(ports)=={'A'} and k.startswith(('sg13cmos5l_antennanp','sg13cmos5l_buf_','sg13cmos5l_inv_'))
        else:
            o,=OUT&ports.keys()
            keys=sorted(ports.keys()-OUT)
            spec={'inputs':keys,'output':o}
            assert types.setdefault(k,spec)==spec
            y=ports[o]
            assert y not in drivers
            drivers[y]=(k,tuple(ports[p] for p in keys))
            simple[c]=y
    assert len(state)==3094 and sum(k in DFF for k,p in state.values())==3088
    assert len(ends)==9938+24 and len(drivers)==count and sum(r[0]=='source' for r in drivers.values())==3216+19
    detail.update(state_elements=len(state),combinational_instances=len(simple))
    return detail,state,drivers,ends

@functools.lru_cache(None)
def vectors(n):
    return tuple(''.join(v) for v in itertools.product('01xz',repeat=n))

def characterize(libs,types):
    base=libs/'sg13cmos5l_stdcell/verilog'
    paths=[(base/f'sg13cmos5l_{s}.v').resolve() for s in ('udp','stdcell')]
    opt=['-g2012','-DSIM','-DGL_TEST','-DFUNCTIONAL']
    names=sorted(types);size=max(len(v['inputs']) for v in types.values())
    src=['`timescale 1ns/1ps','module tables;',f'reg [{size-1}:0] d;',f'wire [0:{len(names)-1}] z;']
    for i,k in enumerate(names):
        data=types[k];n=len(data['inputs'])
        ports=[f'.{p}(d[{n-j-1}])' for j,p in enumerate(data['inputs'])]
        ports.append(f".{data['output']}(z[{i}])")
        src.append(f'{k} dut_{i} ('+', '.join(ports)+');')
    src+=['initial begin']+[f"""d={size}'b{bits}; #10; $display("%b",z);""" for bits in vectors(size)]+['end','endmodule']
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp)/'tables.v').write_text('\n'.join(src)+'\n')
        subprocess.run(['iverilog',*opt,'-s','tables','-o','dut','tables.v',*paths],cwd=tmp,check=True)
        lines=subprocess.check_output(['vvp','dut'],cwd=tmp,text=True).splitlines()
    assert len(lines)==4**size and all(len(q)==len(names) and set(q)<=set('01xz') for q in lines)
    tables={}
    for i,k in enumerate(names):
        n=len(types[k]['inputs'])
        full=''.join(row[i] for row in lines)
        values=full[:4**n]
        assert values*(4**(size-n))==full
        tables[k]={**types[k],'values':values}
    # A sequential UDP cannot emit Z and the two unrestricted buffer
    # primitives on Q cannot create it either. Keep this check tied to
    # the actual functional cell models used for characterization.
    dff_models={}
    for name in sorted(DFF):
        block=paths[1].read_text().split('module '+name+' (',1)[1].split('endmodule',1)[0]
        for fragment in ('ihp_dff_r (int_fwire_IQ,','buf (raw_Q, int_fwire_IQ);','buf (Q, raw_Q);'):
            assert block.count(fragment)==1
        dff_models[name]=hashlib.sha256(block.encode()).hexdigest()
    return dict(options=opt,non_tristate_flip_flops=dff_models,models={f.name:digest(f) for f in paths},tables=tables)

@functools.lru_cache(None)
def reorder(values,order):
    # Each output is tabulated over inputs in lexicographic order 0,1,X,Z.
    # Here order[i] gives the rank of the original input i after sorting by
    # exact child expression. The resulting function uses the sorted order.
    tt=dict(zip(vectors(len(order)),values))
    return ''.join(tt[''.join(bits[i] for i in order)] for bits in vectors(len(order)))

def compare(ref,cand,model):
    assert ref[1].keys()==cand[1].keys() and ref[3].keys()==cand[3].keys()
    changes=[]
    for name,(kind,ports) in sorted(ref[1].items()):
        alt,after=cand[1][name]
        if (kind,ports)==(alt,after):continue
        assert alt in DFF and kind in DFF and ports==after,(name,kind,alt)
        models=model['non_tristate_flip_flops']
        assert models[alt]==models[kind],(name,'different DFF behavior')
        changes.append(dict(instance=name,before=kind,after=alt))
    tables=model['tables']
    lookup={}
    for kind,t in tables.items():
        words=vectors(len(t['inputs']))
        truth=t['values']
        assert len(words)==len(truth) and set(truth)<=set('01x')
        v=dict(zip(words,truth))
        assert all(v[x]==v[x.replace('z','x')] for x in words),kind
        if kind.startswith(('sg13cmos5l_buf_','sg13cmos5l_dlygate')):assert truth=='01xx'
        if kind.endswith('tiehi'):assert truth=='1'
        if kind.endswith('tielo'):assert truth=='0'
        lookup[kind]=v
    ids={}
    def intern(expr):
        return ids.setdefault(expr,len(ids))
    def evaluate(view,control=None):
        info,state,drivers,ends=view
        active=set()
        @functools.lru_cache(None)
        def resolve(n):
            assert n not in active,('Combinational cycle',n)
            node=drivers[n]
            # The flag distinguishes a direct source that can carry Z from
            # the same source through a buffer (where Z becomes X). All
            # combinational cells were checked insensitive to this distinction.
            if node[0]=='source':return intern(node),True,'x'
            kind,inputs=node
            active.add(n)
            args=[resolve(a) for a in inputs]
            active.remove(n)
            key=tuple(q[0] for q in args)
            truth=tables[kind]['values']
            argx=''.join(q[2] for q in args)
            val=lookup[kind][argx]
            if n==control:
                # Perturb only the table of the selected output driver. Every
                # binary input vector must retain its unmodified Boolean value.
                changed=truth.replace('x','0')
                fake=dict(zip(vectors(len(inputs)),changed))
                assert changed!=truth and all(fake[v]==out for v,out in lookup[kind].items() if set(v)<=set('01'))
                truth,val=changed,fake[argx]
            if truth=='01xx':return key[0],False,val
            order=sorted(range(len(key)),key=key.__getitem__)
            rd=tuple(order.index(i) for i in range(len(key)))
            norm=reorder(truth,rd)
            return intern((tuple(sorted(key)),norm)),False,val
        observed={}
        for k,v in sorted(ends.items()):
            code,raw,x=resolve(v)
            observed[k]=(code,raw,x)
        for n in drivers:resolve(n)
        assert resolve.cache_info().currsize==len(drivers)
        return observed
    gold=evaluate(ref)
    actual=evaluate(cand)
    # Retain every distinction between a raw source and a buffered net for
    # pins and RAM. Permit the 0/1/X identity only for matched FF Q sources
    # with an unconditionally driven Q. Report every such connection.
    non_z = set(model['non_tristate_flip_flops'])
    assert non_z == DFF
    # The design contract requires a driven clock. Only count direct clk
    # pin changes at FF CLK and SRAM A_CLK. Never mask any data or other pin.
    clock_changes = []
    buffered = []
    diff = []
    for k in gold:
        a,b = gold[k],actual[k]
        if a==b:continue
        if a[0]==b[0] and a[1]!=b[1] and a[2]==b[2]:
            view=ref if a[1] else cand
            node=view[2][view[3][k]]
            if node==('source','PIN','clk') and k[1] in ('CLK','A_CLK') and k[0] in view[1]:
                clock_changes.append(dict(receiver='/'.join(k),direction='inserted' if a[1] else 'removed'))
                continue
            if node[0]=='source' and node[1] in view[1] and node[2]=='Q' and view[1][node[1]][0] in non_z:
                buffered.append(dict(source=node[1],receiver='/'.join(k),direction='inserted' if a[1] else 'removed'))
                continue
        diff.append((k,a,b))
    if diff:raise AssertionError((len(diff),diff[:4]))
    unique=len(ids)
    target=next(k for k,x in actual.items() if k[0]=='PIN' and x[2]=='x')
    driver=cand[3][target]
    mutated=evaluate(cand,driver)
    assert [k for k in actual if actual[k]!=mutated[k]]==[target]
    assert mutated[target][2]=='0' and gold[target][2]=='x'
    return dict(baseline=ref[0],optimized=cand[0],characterization=model,
        cell_models=len(tables),model_vectors=sum(len(t['values']) for t in tables.values()),
        clock_assumption='clk is driven (not Z)' if clock_changes else None,
        clock_buffer_changes=clock_changes,ff_drive_changes=changes,
        ff_q_buffer_changes=buffered,independent_sources=19+3216,shared_expressions=unique,identical_observations=len(gold),
        direct_source_receivers=sum(raw for code,raw,x in gold.values()),
        negative_control=dict(endpoint='/'.join(target),driver_cell=cand[2][driver][0],input_and_state='all X',unmodified='X',mutated='0'))

def check(baseline,optimized,record,models=None,write=False):
    assert __debug__
    types={}
    a=build(baseline,types)
    b=build(optimized,types)
    if write:
        assert models is not None and not record.exists()
    else:old=json.loads(record.read_text())
    data=characterize(models,types) if models else old['characterization']
    assert {k:{p:t[p] for p in ('inputs','output')} for k,t in data['tables'].items()}==types
    result=compare(a,b,data)
    if write:
        with record.open('x') as out:json.dump(result,out,indent=2,sort_keys=True);out.write('\n')
    else:assert result==old
    print(result['cell_models'],'models,',result['model_vectors'],'four-state vectors,',
          result['identical_observations'],'identical observations,',
          result['direct_source_receivers'],'direct source-to-endpoint wires, X-only control detected at',
          result['negative_control']['endpoint'])
    return result

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('before',type=Path,help='OpenROAD step directory with DEF and logical netlist')
    parser.add_argument('after',type=Path)
    parser.add_argument('record',type=Path)
    parser.add_argument('--models',type=Path,help='IHP libs.ref directory')
    parser.add_argument('--write',action='store_true',help='Write a new report with the characterized cells')
    args=parser.parse_args()
    check(args.before,args.after,args.record,args.models,args.write)
