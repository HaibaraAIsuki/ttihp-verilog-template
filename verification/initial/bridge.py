# SPDX-License-Identifier: Apache-2.0
"""Recover the checked service boundary using physical Q pins and stored bits."""
import csv
import hashlib
import json
from pathlib import Path
import runpy
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
NETLIST = HERE.parent/'v10/netlist'
MAP = runpy.run_path(str(NETLIST/'mapping.py'))
digest = MAP['digest']
N = 3235
GO = 8209
FIRE = GO + 9917
CUT = FIRE + 31


def inputs(folder,stage,capture,netlist):
    replay=json.loads((capture/'replay.json').read_text())
    synthesis, = stage.glob('06-yosys-synthesis')
    floor, = stage.glob('13-openroad-floorplan')
    for name,h in replay['outputs'].items():
        assert digest((synthesis if '.nl.v' in name else capture)/name)==h, name
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)
        original, bridge=MAP['correlate'](synthesis,floor,path)
        emitted=MAP['load'](path/'emitted.json')
    prim=MAP['load'](capture/'primitive.json')
    indices=(folder/'signals.txt').read_text().splitlines()[:N]
    assert len(indices)==len(set(indices))==N
    types={}
    # Match by physical instance and Q pin. A repeater may have displaced
    # the original net name. Never rely on retention of that name.
    meta, state, drivers, _=MAP['build'](netlist,types)
    source={(v[1],v[2]):n for n,v in drivers.items() if v[0]=='source'}
    index={s:i for i,s in enumerate(indices)}
    assert set(source.values())==set(index)
    names=dict(zip(original['cells'],emitted['cells'],strict=True))
    ff=MAP['ff_name']
    seen={}
    for name,cell in prim['cells'].items():
        if ff(name,cell) and name in names:
            assert original['cells'][name]['type'] in MAP['DFF']
            v,=cell['connections']['Q']
            assert v not in seen
            seen[v]=index[source[names[name],'Q']]
        if 'A_DOUT' in cell['connections']:
            for i,v in enumerate(cell['connections']['A_DOUT']):
                assert v not in seen
                seen[v]=index[source[names[name],f'A_DOUT[{i}]']]
    # One PC bit is a constant after legalization. One MAC bit changes
    # implementation. Both are handled in the separate mapping proof and
    # are deliberately excluded here.
    assert len(seen)==3087+128 and len(set(seen.values()))==len(seen)
    def field(name):
        bits=prim['netnames'][name]['bits']
        return [seen[v] if type(v)==int else N+int(v) for v in bits]
    return field,meta,bridge


def observer(field, path):
    names=('soc.go','ready','verified','restart','soc.trap','soc.valid','soc.ack',
           'soc.command_hit[0]','soc.strb','soc.a')
    widths=(1,1,1,1,2,2,2,4,4,32)
    with path.open('w') as f:
        for name,width in zip(names,widths,strict=True):
            bits=field(name)
            assert len(bits)==width
            print(*bits,file=f)


def check(folder,field,meta,bridge,primitive):
    contract=runpy.run_path(str(HERE.parent/'commands/build.py'))
    with tempfile.TemporaryDirectory() as tmp:
        work=Path(tmp)/'cold'
        cfg=contract['cold'](work)
        words=[int(s,16) for s in (work/'words.hex').read_text().splitlines()]
    recorded=json.loads((ROOT/'evidence/v10/commands/summary.json').read_text())
    cold,=[r for r in recorded['cases'] if r['name']=='cold']
    assert cold['verdict']=='proved_at_bound' and cold['contract']==cfg['contract']
    assert cold['fixture']==cfg['fixture']
    assert len(words)==256 and words[3]==0xd203
    assert (folder/'image.bin').read_bytes()==bytes((v>>j)&1 for v in words for j in range(16))*4
    data=(folder/'steps.bin').read_bytes()
    assert len(data)==N*(CUT-GO+1) and set(data)<=set(range(3))
    def at(t):
        i=(t-GO)*N
        return data[i:i+N]+bytes([0,1])
    def value(row,bits):
        assert all(row[i]<2 for i in bits),bits
        return sum(row[b]<<j for j,b in enumerate(bits))
    def bus(name):
        return field('soc.'+name)
    fields={k:bus(k) for k in ('go','ack','valid','a','strb','d','active','fault','bad','trap','rejected','armed')}
    fields.update({k:field(k) for k in ('ready','restart','verified')})
    transactions=[]; requests=0
    for tick in range(GO,CUT+1):
        row=at(tick)
        def read(k):
            return value(row,fields[k])
        assert read('go')==read('ready')==read('verified')==1
        assert not any(read(k) for k in ('fault','bad','trap','rejected','restart'))
        assert read('active')==(15 if tick>=FIRE else 0),(tick,read('active'))
        if tick==FIRE-1:
            assert read('armed')==15
        if tick>=FIRE:
            assert read('armed')==0
        if read('valid') and not read('ack'):
            address=read('a')
            requests+=int(tick<FIRE)
            if address>>8==0x40:
                assert tick<FIRE
                mask=read('strb')
                transactions.append([address,mask,read('d') if mask else 0])
    assert transactions[-3:]==[[0x4028,15,15],[0x4028,0,0],[0x402c,15,1]]
    assert requests==2819 and len(transactions)==1070
    sha=hashlib.sha256(json.dumps(transactions,separators=(',',':')).encode()).hexdigest()
    with (ROOT/'evidence/v10/frontend/cycles.csv').open() as f:
        expected,=[x for x in csv.DictReader(f) if x['core']=='selected' and x['image']=='fast']
    assert sha==expected['mmio_sha256'] and int(expected['launch'])==FIRE-GO
    names=[];checked=set()
    def require(key,v):
        pins=field(key)
        expected=int(v.split("'h")[1],16) if isinstance(v,str) else v
        result=value(at(CUT),pins)
        assert expected==result,(key,result,expected)
        checked.update(n for n in pins if n<N)
        names.append((key,pins,expected))
    for i in range(4):
        for k,v in (cfg['contract']['engine']|{'x':0,'tx':0}).items():
            key='insn' if k=='word_q' else k
            require(f'soc.engine[{i}].genblk1.p.'+key,v)
    for kind,prefix in [('group','soc.group.'),('soc','soc.'),('router','soc.ports.')]:
        for k,v in cfg['contract'][kind].items():
            require(prefix+k,v)
    for key,value_expected in [('soc.wide',0),('soc.go',1),('ready',1),('restart',0)]:
        require(key,value_expected)
    return dict(go_sample=GO,all_running_sample=FIRE,boundary_sample=CUT,
                rtl_half_step=cold['half_step'],mmio_sha256=sha,requests=requests,mmio=len(transactions),
                contract_fields=len(names),unique_source_bits=len(checked),
                values_sha256=hashlib.sha256(json.dumps(names,sort_keys=True).encode()).hexdigest(),
                private_bits=4*256*16,private_sha256=digest(folder/'image.bin'),
                netlist=meta['netlist_sha256'],synthesis=bridge['synthesis_json_sha256'],
                primitive=primitive,fixture=cfg['fixture']['words.hex'])
