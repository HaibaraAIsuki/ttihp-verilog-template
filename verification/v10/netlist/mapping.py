#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Prove binary one-step equivalence at each mapping boundary in this build.

Compare generic single-bit primitives, the mapped FF stage, and post-ABC
IHP cells. Cross-reference the exact emitted Verilog to the JSON and the
first OpenROAD database. RAM outputs are independent shared inputs. Check
all RAM controls including disabled ports, the full state transition and
the public interface. See README.md for the explicit refinement of don't
cares and the reset relation. This does not prove the RTL elaborator.
"""
import argparse
from collections import Counter
import itertools
import json
from pathlib import Path
import re
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from equiv4 import DFF, MEM, TOP, build, digest, read_netlist


def load(path):
    return json.loads(path.read_text())['modules'][TOP]


def flatten_pins(module):
    for name, cell in module['cells'].items():
        for port, bus in cell['connections'].items():
            for i, net in enumerate(bus):
                yield (name, f'{port}[{i}]' if len(bus)>1 else port), net
    for port, spec in module['ports'].items():
        bus = spec['bits']
        for i, net in enumerate(bus):
            yield ('PIN', f'{port}[{i}]' if len(bus)>1 else port), net


def correlate(folder, floor, out):
    # The independent Verilog reader assigns the bits the same dense
    # indices here. Verify every individual connection, no reliance on
    # assumed order of the physical cells.
    nl, = folder.glob('*.nl.v')
    raw = Path(str(nl)+'.json')
    original = load(raw)
    assert '"' not in str(nl)
    subprocess.run(['yosys', '-q', '-p',
                    f'read_verilog "{nl}"; write_json emitted.json'], cwd=out, check=True)
    parsed = load(out/'emitted.json')
    assert original['ports']==parsed['ports']
    a,b = original['cells'],parsed['cells']
    assert len(a)==len(b)
    for (x,u),(y,v) in zip(a.items(), b.items()):
        assert u['type']==v['type'] and u['connections']==v['connections'],(x,y)
        if not u['hide_name']:assert x==y
    nl2, = floor.glob('*.nl.v')
    cells,pins,_ = read_netlist(nl2)
    assert cells=={n:c['type'] for n,c in b.items()}
    mapped = dict(flatten_pins(parsed))
    assert mapped.keys()==pins.keys()
    pairs={(pins[k],mapped[k]) for k in pins}
    assert len(pairs)==len(set(mapped.values()))==len(set(pins.values()))
    layout=build(floor,{})[0]
    layout.update(synthesis_netlist_sha256=digest(nl),synthesis_json_sha256=digest(raw),
                  verified_connections=len(pins),net_bijection=len(pairs))
    return original,layout


def ff_name(n,c):
    return n if 'DFF' in c['type'] or c['type'] in DFF else None


def bit(w):
    assert len(w)==1
    if isinstance(w[0],int): return f'n{w[0]}'
    assert w[0] in ('0','1'),w
    return 'c'+w[0]


def rows(count):
    return itertools.product((0,1),repeat=count)


def word(seq):
    return ''.join(map(str,seq))


def primitive(op, v):
    if op=='$_MUX_':return v['B'] if v['S'] else v['A']
    if op=='$_NOT_':return 1-v['A']
    x,y=v['A'],v['B']
    return {'$_AND_':x&y, '$_OR_':x|y, '$_XOR_':x^y, '$_XNOR_':1^(x^y),
        '$_NAND_':1^(x&y), '$_NOR_':1^(x|y), '$_ANDNOT_':x&(1-y),
        '$_ORNOT_':x|(1-y)}[op]


def memory(kind):return bool(re.fullmatch(MEM,kind))


def ff_function(kind,v):
    """Positive edge convention. Invert negative clocks. Reset_B is active-low."""
    if kind in DFF:return v['CLK'],v['RESET_B'],v['D']
    if kind=='$_DFF_PN0_':return v['C'],v['R'],v['D']
    m = re.fullmatch(r'\$_(S?DFF(?:CE|E)?)_([PN])([PN][01])?([PN])?_',kind)
    assert m,kind
    cls,pol,reset,en=m.groups()
    assert bool(en)==cls.endswith('E') and bool(reset)==cls.startswith('S')
    clk=v['C']^(pol=='N')
    if en and v['E']==(en=='N') and cls=='SDFFCE':
        return clk,1,v['Q']
    if reset and v['R']==(reset[0]=='P'):return clk,1,int(reset[1])
    if en and v['E']==(en=='N'):return clk,1,v['Q']
    return clk,1,v['D']


def blif(module, dest, models, alias, dropped, labels, mutate=False):
    """Use shared cutpoint names. One PLA per combinational cell or FF pin."""
    sources,ends,lines = {},{},[]
    def table(keys,net,values):
        values=tuple(values)
        assert len(values)==2**len(keys) and set(values)<={0,1}
        lines.append('.names '+' '.join([*keys,net]))
        for v,s in zip(rows(len(keys)),values):
            if s:lines.append((word(v)+' ' if v else '')+'1')
    def copy(src,dst):table([src],dst,[0,1])
    table([], 'c0', [0])
    table([], 'c1', [1])
    for port,spec in module['ports'].items():
        for idx,value in enumerate(spec['bits']):
            bank=sources if spec['direction']=='input' else ends
            bank['PIN',port,idx]=bit([value])
    refinements=[]
    for name,c in module['cells'].items():
        kind=c['type']
        con=c['connections'].copy()
        if kind=='$scopeinfo':
            assert not con
            continue
        if memory(kind):
            for port,bus in con.items():
                bank=sources if port=='A_DOUT' else ends
                for i,v in enumerate(bus):bank[name,port,i]=bit([v])
            continue
        if ff_name(name,c):
            key=alias.get(name,name)
            if name==dropped:
                copy('c0',bit(con['Q']))
            else:sources[key,'Q',0]=bit(con['Q'])
            for idx,pin in enumerate(('CLK','RESET_B','D')):
                if name==dropped and idx!=2:continue
                # Avoid unused FF data inputs influencing the clock truth table.
                ports=sorted(con)
                signal='f'+str(len(ends))
                table([bit(con[k]) for k in ports],signal,
                      (ff_function(kind,dict(zip(ports,v)))[idx] for v in rows(len(ports))))
                ends[key,pin,0]=signal
        elif kind.startswith('$_'):
            # These five X leaves are don't-care arms of internal muxes.
            # Choose their sibling arm as a binary refinement. Record each.
            if any(w==['x'] for w in con.values()):
                assert kind=='$_MUX_' and con['S']!=['x']
                key='A' if con['A']==['x'] else 'B'
                con[key]=con['B' if key=='A' else 'A']
                refinements.append([name,key,con[key]])
                copy(bit(con[key]),bit(con['Y']))
                continue
            output=bit(con.pop('Y'))
            ports=sorted(con)
            table([bit(con[k]) for k in ports],output,
                  (primitive(kind,dict(zip(ports,v))) for v in rows(len(ports))))
        else:
            t=models[kind]
            ports=t['inputs']
            assert set(con)==set(ports)|{t['output']}
            tt=dict(zip(map(word,itertools.product('01xz',repeat=len(ports))),t['values']))
            table([bit(con[k]) for k in ports], bit(con[t['output']]),
                  (int(tt[word(v)]) for v in rows(len(ports))))
    old=labels.get('removed')
    if old and not dropped:ends[old,'D',0]='c0'
    assert len(sources)==3235 and len(ends)==9962+bool(old)
    assert labels.setdefault('inputs',sorted(sources))==sorted(sources)
    assert labels.setdefault('outputs',sorted(ends))==sorted(ends)
    inputs=['i'+str(k) for k in range(len(sources))]
    outputs=['o'+str(k) for k in range(len(ends))]
    for k,d in zip(inputs,sorted(sources)):copy(k,sources[d])
    for k,d in zip(outputs,sorted(ends)):
        if mutate and d==('PIN','uio_oe',0):table([ends[d]],k,[1,0])
        else:copy(ends[d],k)
    header=['.model ppe','.inputs '+' '.join(inputs),'.outputs '+' '.join(outputs)]
    dest.write_text('\n'.join(header+lines+['.end','']))
    return dict(sha256=digest(dest),x_refinements=refinements,
                types=Counter(c['type'] for c in module['cells'].values()))


def run_cec(out, a, b, negative=None):
    log=out/(a+'-'+b+'.log')
    cmd=['yosys-abc','-c', f'cec -T 600 -C 100000 {a}.blif {b}.blif']
    proc=subprocess.run(cmd,cwd=out,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,check=True,text=True)
    log.write_text(proc.stdout)
    print(proc.stdout[-450:],flush=True)
    expected='Networks are NOT EQUIVALENT' if negative is not None else 'Networks are equivalent'
    assert expected in proc.stdout and 'Error:' not in proc.stdout, str(log)
    if negative is not None:
        assert re.findall(r'^Output o([0-9]+):',proc.stdout,re.M)==[str(negative)],log
    return dict(command=cmd,log=log.name,negative=negative is not None,expected_flip=negative)


def main():
    assert __debug__
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['snapshots','synthesis','floorplan','four_state','result']:
        p.add_argument(name,type=lambda s:Path(s).resolve())
    a=p.parse_args()
    out=a.result
    out.mkdir()
    replay=json.loads((a.snapshots/'replay.json').read_text())
    for name,expected in replay['outputs'].items():
        path=(a.synthesis if '.nl.v' in name else a.snapshots)/name
        assert digest(path)==expected, name
    mapped,bridge=correlate(a.synthesis,a.floorplan,out)
    eco=json.loads(a.four_state.read_text())
    for k in ['netlist_sha256','def_sha256']:assert eco['baseline'][k]==bridge[k]
    models=eco['characterization']['tables']
    cell_tests=json.loads((a.snapshots/'cells/model.json').read_text())
    for filename,h in eco['characterization']['models'].items():
        assert cell_tests['models'][filename]==h
    assert len(cell_tests['vectors'])==27 and cell_tests['total']==826
    stages={'primitive':load(a.snapshots/'primitive.json'),'legal':load(a.snapshots/'legal.json'),
            'dff':load(a.snapshots/'dff.json'),'mapped':mapped}
    ff={stage:{n:c for n,c in data['cells'].items() if ff_name(n,c)} for stage,data in stages.items()}
    f0,f1=ff['primitive'],ff['legal']
    assert len(f0)==3089 and len(f1)==3088
    assert f1.keys()==ff['dff'].keys()==ff['mapped'].keys()
    def owner(stage,signal,idx):
        net=stages[stage]['netnames'][signal]['bits'][idx]
        return next(n for n,c in ff[stage].items() if c['connections']['Q']==[net])
    prev=owner('primitive','soc.mac_io.length',11)
    now=owner('legal','soc.mac_io.length',11)
    pc='soc.core[0].genblk1.cpu.'
    removed=owner('primitive',pc+'reg_pc',0)
    assert removed==owner('primitive',pc+'reg_next_pc',0)
    assert f0.keys()-f1.keys()=={prev,removed} and f1.keys()-f0.keys()=={now}
    assert all(stages['legal']['netnames'][pc+n]['bits'][0]=='0' for n in ('reg_pc','reg_next_pc'))
    labels={'removed':removed}
    record={'physical_bridge':bridge,'pc0':removed,'mac11':[prev,now],
            'models':digest(a.four_state),'graphs':{},'proofs':[]}
    for name,m in stages.items():
        observed={c['type'] for c in m['cells'].values() if c['type'].startswith('$_') or c['type'] in DFF}
        assert observed <= set(cell_tests['vectors'])
        early=name=='primitive'
        desc=blif(m,out/(name+'.blif'),models,{prev:now} if early else {},
                  removed if early else None,labels)
        assert len(desc['x_refinements'])==(5 if early else 0)
        record['graphs'][name]=desc
    (out/'pins.json').write_text(json.dumps(labels,indent=1)+'\n')
    record['input_count']=len(labels['inputs'])
    record['output_count']=len(labels['outputs'])
    for i,j in [('legal','dff'),('dff','mapped'),('primitive','legal')]:
        record['proofs'].append(run_cec(out,i,j))
    blif(mapped,out/'corrupt.blif',models,{},None,labels,mutate=True)
    record['proofs'].append(run_cec(out,'dff','corrupt',negative=labels['outputs'].index(('PIN','uio_oe',0))))
    record['capture_sha256']=digest(a.snapshots/'replay.json')
    record['cell_tests_sha256']=digest(a.snapshots/'cells/model.json')
    print('PASS 3 mapping boundaries and OE negative control',record['input_count'],'inputs',record['output_count'],'outputs')
    (out/'proof.json').write_text(json.dumps(record,indent=2,sort_keys=True)+'\n')


if __name__=='__main__':main()
