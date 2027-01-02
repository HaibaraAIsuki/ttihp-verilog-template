#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Relate post-process word operators to the exact generic gate network.

The post-process cut retains all RAM and top-level pins. Compare state under
the explicit relation below. X in a next-state word permits a binary choice
for that bit. An extra obligation forbids X on any pin or SRAM input.
Sequential reachability of the recoded gate states is checked by domains.py.
"""
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mapping import load, digest

CPU = 'soc.core[0].genblk1.cpu.'
IDLE = ('mem_valid mem_do_wdata mem_do_rdata mem_do_prefetch mem_do_rinst '
        'mem_state trap decoder_trigger decoder_pseudo_trigger').split()
# Index within the synthesized vector -> original integer code. The fourth
# soc.sel bit became redundant. All three stored bits low selects status.
FSM = {'soc.sel': [0,2,1,3], 'soc.mac_io.state': [0,2,1,3],
       CPU+'mem_wordsize': [0,2,1], CPU+'cpu_state': [128,64,32,8,4,2,1]}


def bus(bits):
    """Construct a Verilog vector from least-significant bit first."""
    return '{'+','.join(reversed(bits))+'}'


def read_ports(base):
    meta = json.loads((base/'pins.json').read_text())
    return tuple({tuple(p): j for j,p in enumerate(meta[key])} for key in ('inputs','outputs'))


def registers(g,base):
    record = json.loads((base/'proof.json').read_text())
    assert digest(base/'primitive.blif') == record['graphs']['primitive']['sha256']
    by_q = {}
    for name,c in g['cells'].items():
        if 'DFF' not in c['type']:
            continue
        assert c['connections']['C']==g['ports']['clk']['bits']
        if name==record['mac11'][0]:
            name=record['mac11'][1]
        q, = c['connections']['Q']
        assert q not in by_q
        by_q[q]=(name,c)
    assert len(by_q)==3089
    return by_q, record['pc0']


def duplicates(wires):
    # Yosys memory_dff numbered the second source register as read port 0.
    # Each duplicated bit is checked against both the old D function here
    # and the actual named FF in the sequential proof.
    count=0
    for name,bits in wires.items():
        hit=re.fullmatch(r'\$\\(soc\..*)\.(cpuregs|rx|tx)\$rdreg\[([01])\]\$q',name)
        if hit:
            owner,kind,i=hit.groups()
            leaf='decoded_rs'+str(2-int(i)) if kind=='cpuregs' else kind[0]+'r'
            count += len(bits)
            yield name,bits,owner+'.'+leaf
    assert count==18


def word_cut(module, dest):
    """Cut every DFF and black-box memory. Keep the unmodified combinational operators."""
    ins,outs,q,d,edge,rst,cells={},{},{},{},{},{},{}
    for name,spec in module['ports'].items():
        bank=ins if spec['direction']=='input' else outs
        for j,bit in enumerate(spec['bits']):
            bank['PIN',name,j]=bit
    labels=defaultdict(list)
    for name,spec in module['netnames'].items():
        if not spec['hide_name']:
            for j,bit in enumerate(spec['bits']):
                labels[bit].append((name,j))
    for name,c in module['cells'].items():
        p=c['connections']
        if c['type'] in ('$adff','$dff'):
            params=c['parameters']
            assert p['CLK']==module['ports']['clk']['bits']
            if c['type']=='$adff':
                assert int(params['ARST_POLARITY'],2)==int(params['ARST_VALUE'],2)==0
            for a,b in zip(p['Q'],p['D'],strict=True):
                assert a not in q and labels[a]
                q[a],d[a]=labels[a],b
                edge[a]=int(params['CLK_POLARITY'],2)
                if 'ARST' in p:
                    rst[a]=p['ARST'][0]
        elif c['type'].startswith('RM_'):
            for port,bits in p.items():
                bank=ins if port=='A_DOUT' else outs
                for j,bit in enumerate(bits):
                    bank[name,port,j]=bit
        elif c['type']!='$scopeinfo':
            cells[name]=c
    assert (len(q),len(rst),len(ins),len(outs))==(3345,2,147,698)
    inputs=[ins[k] for k in sorted(ins)]+sorted(q)
    outputs=[outs[k] for k in sorted(outs)]+[d[k] for k in sorted(q)]+[rst[k] for k in sorted(rst)]
    assert len(inputs)==len(set(inputs))
    ports=dict(data=dict(direction='input',bits=inputs),value=dict(direction='output',bits=outputs))
    netnames={k:dict(hide_name=0,bits=v['bits'],attributes={}) for k,v in ports.items()}
    cut=dict(attributes={},ports=ports,cells=cells,netnames=netnames)
    (dest/'operators.json').write_text(json.dumps(dict(modules=dict(source=cut))))
    return ins,outs,q,edge,rst


def miter(r,g,base,dest,first=False):
    ins,outs,q,pos,rst=word_cut(r,dest)
    ix,ox=read_ports(base)
    regs,removed=registers(g,base)
    bf={k:n for k,(n,c) in regs.items()}
    wires={name:spec['bits'] for name,spec in g['netnames'].items()}
    old={name:spec['bits'] for name,spec in r['netnames'].items()}
    defs,claims,why,valids=[],[],[],[]
    used_o,used_i=set(),set()
    pin={k:j for j,k in enumerate(sorted(ins))}
    obs={k:j for j,k in enumerate(sorted(outs))}
    addr={v:j+len(ins) for j,v in enumerate(sorted(q))}
    value={v:j+len(outs) for j,v in enumerate(sorted(q))}
    rsel={v:j+len(outs)+len(q) for j,v in enumerate(sorted(rst))}
    clk=f"data[{pin['PIN','clk',0]}]"

    # At power-up, construct one matching word state for every physically
    # possible gate state. Fixed values below are *reference* FF choices.
    # The gate receives independent seed or free bits, apart from the
    # two synchronizer stages which asynchronous deselection has cleared.
    fixed={}
    gated={}
    fresh=[]

    def fix(k,expr):
        assert addr[k] not in fixed
        fixed[addr[k]]=expr

    def any_bit():
        fresh.append(f'free[{len(fresh)}]')
        return fresh[-1]

    def claim(cond,cat,detail):
        why.append((cat,detail))
        claims.append(cond)

    def sink(k):
        used_o.add(k)
        return f'go[{ox[k]}]'

    def link(k,expr):
        assert k not in used_i
        used_i.add(k)
        if k[1]=='Q':
            gated[k]=expr
        defs.append(f'assign gi[{ix[k]}] = {expr};')

    def ref(k):
        return f'data[{addr[k]}]'

    def mismatch(j,other):
        return f'(!mx[{j}] && (md[{j}] != ({other})))'

    def control(k,v):
        name=bf[k]
        if name==removed:
            claim(sink((name,'D',0)),'pc0','removed')
            return
        rb=sink((name,'RESET_B',0))
        if v in rsel:
            claim(mismatch(rsel[v],rb),'rst',q[v])
        else:
            claim('!'+rb,'rst',q[v])
        expected=clk if pos[v] else '!'+clk
        claim(sink((name,'CLK',0))+' != '+expected,'clk',q[v])

    for k,j in pin.items():
        link(k,f'data[{j}]')
    for k,j in obs.items():
        gates=sink(k)
        if not first:
            claim(mismatch(j,gates),'pin',k)
            claim(f'mx[{j}]','x_boundary',k)
        elif k[0]=='PIN' or k[1] in ('A_MEN','A_BIST_EN'):
            # Inactive address and data may differ on the first edge.
            claim(f'mx[{j}] || md[{j}] || '+gates,'init_quiet',k)

    # The CPU width is uninitialized during reset. Before the first live
    # fetch, allow unrelated old and gate encodings and require all boundary
    # and other state functions to match. Include width on the first fetch.
    idle_bits=[ref(k) for key in IDLE for k in old[CPU+key]]
    idle='(!'+bus(idle_bits)+' && '+ref(old[CPU+'cpu_state'][6])+')'
    released='('+ref(old['release_pipe'][1])+' && !'+ref(old['restart'][0])+' && '+ref(old['soc.go'][0])+')'
    if first:
        valids.append(f"!(data[{pin['PIN','ena',0]}] && data[{pin['PIN','rst_n',0]}])")
        for v in old['release_pipe']:
            fix(v,"1'b0")
        # A stale request and acknowledgement can load mem_rdata_q even
        # on a reset edge. The uninitialized one-hot bus selector can be
        # multi-hot. Use the reset-discarded status word to provide the
        # same value to the reference CPU. No legal selector is assumed
        # at gate power-up. Its three bits and all 32 status bits are free.
        for v in old['soc.sel']:
            fix(v,"1'b1")
        for j,v in enumerate(old['soc.status']):
            fix(v,sink((bf[wires[CPU+'mem_rdata_q'][j]],'D',0)))
    else:
        defs.extend(['wire inactive = unreset[3];','assign live = '+released+';'])
        valids.append('(!inactive || '+idle+')')
    fgroup=set()
    for name,ids in FSM.items():
        ary=old[name]
        fgroup.update(ary)
        now=bus([ref(v) for v in ary])
        cold=name==CPU+'mem_wordsize'
        states=' || '.join(f'({now} == {x})' for x in ids)
        if not first:
            valids.append('('+('inactive || ' if cold else '')+states+')')
        mask=bus([f'mx[{value[v]}]' for v in ary])
        nxt=bus([f'md[{value[v]}]' for v in ary])
        for index,(k,x) in enumerate(zip(wires[name],ids,strict=True)):
            if k not in bf:
                assert name=='soc.sel' and x==3
                continue
            src=(f'inactive ? unreset[{index}] : ' if cold else '')+f'({now} == {x})'
            link((bf[k],'Q',0),any_bit() if first else src)
            control(k,ary[0])
            match=f"((({nxt} ^ {len(ary)}'d{x}) & ~{mask}) == 0)"
            out=sink((bf[k],'D',0))
            check=f'({out} ? !{match} : (({mask} == 0) && {match}))'
            if cold and first:
                continue
            if cold:
                check='(!inactive || live) && '+check
            claim(check,'fsm',(name,x))

    # All visible aliases of each word bit must agree on a single gate FF.
    # Redundant state is free on the input side. An omitted next-state bit
    # may not affect any checked function. Tied bits must remain tied.
    grouped=defaultdict(list)
    ignored=[]
    for v,candidates in q.items():
        if v in fgroup:
            continue
        aliases={wires[n][j] for n,j in candidates if n in wires and j<len(wires[n])}
        assert len(aliases)<=1
        k=next(iter(aliases),'x')
        if k=='x' or (isinstance(k,int) and k not in bf):
            ignored.append(v)
            continue
        if k=='0' or bf.get(k)==removed:
            if first:
                fix(v,"1'b0")
            else:
                valids.append('!'+ref(v))
            claim(mismatch(value[v],"1'b0"),'tie',candidates[0])
            if k in bf and k not in grouped:
                control(k,v)
        else:
            if k in grouped:
                if first:
                    fix(v,ref(grouped[k][0]))
                else:
                    valids.append('('+ref(v)+' == '+ref(grouped[k][0])+')')
            else:
                arbitrary=first and v in old['soc.status']
                link((bf[k],'Q',0),any_bit() if arbitrary else ref(v))
                control(k,v)
            claim(mismatch(value[v],sink((bf[k],'D',0))),'direct',candidates[0])
        grouped[k].append(v)
    for name,bits,signal in duplicates(wires):
        for k,v in zip(bits,old[signal],strict=True):
            link((bf[k],'Q',0),any_bit() if first else ref(v))
            control(k,v)
            claim(mismatch(value[v],sink((bf[k],'D',0))),'ramread',(name,signal,v))
    assert len(ignored)==235
    assert set(ix)==used_i and set(ox)==used_o
    nx=len(ins)+len(q)
    no=len(outs)+len(q)+len(rst)
    args=[f'.i{j}(gi[{j}])' for j in range(len(ix))]+[f'.o{j}(go[{j}])' for j in range(len(ox))]
    with (dest/'miter.v').open('w') as f:
        def put(x):
            print(x,file=f)
        if first:
            assert len(fresh)==67 and len(valids)==1
            # Every non-reset gate Q gets a distinct unmodified input bit.
            direct={ref(v) for v in q if addr[v] not in fixed}
            reset={ref(v) for v in old['release_pipe']}
            assert len(gated)==len(set(gated.values()))==3088
            assert set(gated.values())<=direct | reset | set(fresh)
            assert reset<=set(gated.values())
            put(f'module miter(input [{nx-1}:0] seed, input [{len(fresh)-1}:0] free,')
            put(f'output [{len(claims)-1}:0] diff, output valid, output trigger);')
            put(f'wire [{nx-1}:0] data;')
            for i in range(nx):
                put(f'assign data[{i}] = '+fixed.get(i,f'seed[{i}]')+';')
        else:
            put(f'module miter(input [{nx-1}:0] data, input [3:0] unreset,')
            put(f'output [{len(claims)-1}:0] diff, output live, output valid, output trigger);')
        put(f'wire [{no-1}:0] md,mx; wire [{len(ix)-1}:0] gi; wire [{len(ox)-1}:0] go;')
        put('source spec(.data(data),.value_d(md),.value_x(mx));')
        put('ppe primitive_gate('+',\n'.join(args)+');')
        for l in defs:
            put(l)
        put('assign valid = '+' &&\n'.join(valids)+';')
        for j,expr in enumerate(claims):
            put(f'assign diff[{j}] = {expr};')
        put('assign trigger=valid && (|diff);')
        put('endmodule')
    counts=Counter(x[0] for x in why)
    expected=dict(clk=3088,rst=3088,direct=3075,tie=21,ramread=18,pc0=1)
    if first:
        expected.update(init_quiet=36,fsm=14)
    else:
        expected.update(pin=698,x_boundary=698,fsm=17)
    assert counts==expected
    (dest/'terms.json').write_text(json.dumps(dict(why=why,unused=[q[v] for v in ignored],
                                                 constraints=valids,fixed=fixed),indent=1)+'\n')
    return counts


def checked_cuts(src,base):
    meta=json.loads((src/'replay.json').read_text())
    pair=json.loads((base/'proof.json').read_text())
    assert pair['capture_sha256']==digest(src/'replay.json')
    for name in ('word.json','primitive.json'):
        assert meta['outputs'][name]==digest(src/name)
    return load(src/'word.json'),load(src/'primitive.json')


PREPARE="""read_json operators.json
hierarchy -top source
check -assert
xprop -required -formal -split-outputs -assume-def-inputs
chformal -remove
opt_clean
read_blif primitive.blif
read_verilog miter.v
hierarchy -check -top miter
flatten
proc
opt_clean
check -assert
"""


def initial(src,base,dest):
    r,g=checked_cuts(src,base)
    dest.mkdir()
    counts=miter(r,g,base,dest,first=True)
    shutil.copyfile(base/'primitive.blif',dest/'primitive.blif')
    (dest/'encode.ys').write_text(PREPARE+"""
opt -full
sat -verify -set valid 1 -prove trigger 0 -show diff -timeout 240
""")
    cmd=['yosys','-s','encode.ys']
    with (dest/'proof.log').open('w') as log:
        subprocess.run(cmd,cwd=dest,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=360)
    assert 'SAT proof finished - no model found: SUCCESS!' in (dest/'proof.log').read_text()
    meta=dict(counts=counts,command=cmd,gates_arbitrary=3086,gate_async_reset=2,
              capture=digest(src/'replay.json'),mapping=digest(base/'proof.json'),
              evidence={p.name:digest(p) for p in sorted(dest.iterdir())})
    (dest/'proof.json').write_text(json.dumps(meta,indent=2,sort_keys=True)+'\n')
    print('PASS reset',sum(counts.values()),'checks for all deselected gate states')


def run(src,base,dest):
    r,g=checked_cuts(src,base)
    dest.mkdir()
    counts=miter(r,g,base,dest)
    shutil.copyfile(base/'primitive.blif',dest/'primitive.blif')
    # Exercise the *actual* valid and live predicates. Discard the datapath
    # only on a copy of the design, then prove the full trigger below.
    modes=[('active',1,0),('restart',1,15),('idle',0,15)]
    witnesses='\n'.join(
        f'sat -set valid 1 -set live {live} -set unreset {bits} -show data -dump_json {name}.json'
        for name,live,bits in modes)
    (dest/'encode.ys').write_text(PREPARE+"""design -save comparison
delete -output w:trigger w:diff
opt_clean -purge
"""+witnesses+"""
design -load comparison
delete -output w:diff w:valid w:live
opt_clean -purge
opt -fast
techmap
opt -fast
aigmap
opt_clean
check -assert
stat
write_aiger -symbols signal.aig
""")
    enc=['yosys','-s','encode.ys']
    with (dest/'encode.log').open('w') as log:
        subprocess.run(enc,cwd=dest,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=360)
    assert (dest/'encode.log').read_text().count('SAT solving finished - model found:')==len(modes)
    assert all((dest/(name+'.json')).stat().st_size for name,_,_ in modes)
    with (dest/'signal.aig').open('rb') as fp:
        fmt,m,i,l,o,a=fp.readline().split()
    assert fmt==b'aig' and int(i)>0 and int(l)==0 and int(o)==1 and int(a)>0
    cmd=['yosys-abc','-c','read_aiger signal.aig; print_stats; dprove -T 400']
    with (dest/'proof.log').open('w') as log:
        subprocess.run(cmd,cwd=dest,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=480)
    report=(dest/'proof.log').read_text()
    assert re.search(r'^UNSATISFIABLE\s+Time =',report,re.M),report[-300:]
    meta=dict(counts=counts,witnesses=modes,commands=[enc,cmd],result='UNSATISFIABLE',
              capture=digest(src/'replay.json'),mapping=digest(base/'proof.json'),
              evidence={p.name:digest(p) for p in sorted(dest.iterdir())})
    (dest/'proof.json').write_text(json.dumps(meta,indent=2,sort_keys=True)+'\n')
    print('PASS word to primitive',sum(counts.values()),'comparisons,',len(modes),'domain witnesses')


if __name__=='__main__':
    assert __debug__
    src,base,dest=(Path(p).resolve() for p in sys.argv[1:])
    run(src,base,dest)
    initial(src,base,dest/'initial')
