#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check joint READ responses at a specified half step. Include two negative controls."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import runpy
import tempfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
make=runpy.run_path(str(HERE/"build.py"))["make"]
CASES={
    'peak': (5,False,False,False),
    'flipped_bit': (5,False,True,False),
    'early_peak': (5,False,False,True),
    'reserve': (6,False,False,False),
    'reserve_skew': (6,True,False,False),
    'peak_skew': (5,True,False,False),
}


def invoke(path,name,*args):
    with (path/name).open('wb') as log:
        subprocess.run(args,cwd=path,stdout=log,stderr=subprocess.STDOUT,check=True)


def digest(file):
    with file.open('rb') as s:
        return hashlib.file_digest(s,'sha256').hexdigest()


def replay(out,address,cfg):
    template=(out/'quad.sv').read_text()
    def edit(src,dst):
        nonlocal template
        assert template.count(src)==1
        template=template.replace(src,dst)
    edit('always @($global_clock) clk<=!clk;','always #5 clk=!clk;')
    edit('(* anyseq *) reg [3:0] feedback;', "wire [3:0] feedback=0;")
    edit('(* anyconst *) reg [27:0] addresses;',f"wire [27:0] addresses=28'h{address:07x};")
    edit('if(!drive || data!=(expected[7-b]^', 'if(drive!==1 || data!==(expected[7-b]^')
    edit('always @* begin\n   // Only query this assertion at 2*FINISH. The bound itself is checked.\n   assert(tick==FINISH && !control_error && !wrong && !missing);',
         '''always @(negedge clk) if (tick==FINISH) begin
   $display("RESULT %d %h %b %b %b",tick,addresses,control_error,wrong,missing);
   if(control_error!==0 || missing!==0) $fatal(1,"command failure");
   $finish;''')
    (out/'replay.sv').write_text(template)
    invoke(out,'compile.log','iverilog','-g2012','-DPPE_PORTABLE_RAM','-s','quad',
           'ppe_sample_filter.v','ppe_engine.v','router.v','mac.v','stream.v','replay.sv',
           '-o','replay.vvp')
    invoke(out,'simulation.log','vvp','-N','replay.vvp')
    report=(out/'simulation.log').read_text()
    row,=re.findall(r'^RESULT\s+(\d+) (\w+) 0 ([01]{4}) 0000$',report,re.M)
    assert int(row[0])==cfg['finish'] and int(row[1],16)==address
    return row[2]


def check(name,out,review):
    flags=CASES[name]
    negative=flags[2] or flags[3]
    if not review:
        make(out,*flags)
        invoke(out,'out.log','yosys','-Q','-ql','build.log','model.ys')
    cfg=json.loads((out/'setup.json').read_text())
    k=cfg['half_step']
    assert k==2*cfg['finish'] and cfg['low']==flags[0]
    if not review:
        invoke(out,'btor.log','btormc','-v','-kmin',str(k),'-kmax',str(k),'quad.btor')
    with tempfile.TemporaryDirectory() as tmp:
        folder=Path(tmp)/'check'
        make(folder,*flags)
        assert (out/'setup.json').read_bytes()==(folder/'setup.json').read_bytes()
        for key,value in cfg['fixture'].items():
            assert digest(out/key)==value
        invoke(folder,'rebuild.log','yosys','-Q','-ql','build.log','model.ys')
        assert digest(folder/'quad.btor')==digest(out/'quad.btor')
    model=(out/'quad.btor').read_text()
    assert not re.search(r'^\d+ constraint ',model,re.M)
    assert len(re.findall(r'^\d+ bad ',model,re.M))==1
    sort,state=re.search(r'^\d+ uext (\d+) (\d+) 0 addresses ;',model,re.M).groups()
    assert f'\n{sort} sort bitvec 28\n' in model
    assert re.search(fr'^\d+ next {sort} {state} {state}$',model,re.M)
    states=re.findall(r'^(\d+) state ',model,re.M)
    log=(out/'btor.log').read_text()
    assert f'calling BMC on 1 properties from bound {k} up-to maximum bound k = {k}' in log
    assert '1 bad, 0 constraints' in log
    assert f'checking forward frame bad state property 0 at bound k = {k}' in log
    addr=0x5a0ff81
    result=dict(name=name,low=cfg['low'],high=cfg['high'],lead=cfg['leads'],
                early=cfg['early'],flip=cfg['flip'],finish=cfg['finish'],checked_half_step=k,
                address_bits=28,model=digest(out/'quad.btor'),fixture=cfg['fixture'],
                verdict='counterexample' if negative else 'proved_at_bound')
    if negative:
        assert f'bad state property 0 reachable at bound k = {k} SATISFIABLE' in log
        witness,=re.findall(r'^sat\nb0\n.*?^\.\n',log,re.M|re.S)
        assert f'\n#{k}\n' in witness and f'\n@{k}\n' in witness
        (out/'witness.btor').write_text(witness)
        invoke(out,'recheck.log','btorsim','-c','quad.btor','witness.btor')
        key=states.index(state)
        a,=re.findall(fr'^{key} ([01]{{28}}) state{key}#0$',witness,re.M)
        addr=int(a,2)
        result['address']=[(addr>>(7*i))&127 for i in range(4)]
    else:
        assert f'bad state property 0 at bound k = {k} UNSATISFIABLE' in log
        assert '\nsat\n' not in log
    failed=replay(out,addr,cfg)
    if flags[2]:
        assert failed=='1000'
    elif flags[3]:
        assert failed!='0000'
    else:
        assert failed=='0000'
    result['replay_mask']=failed
    print('PASS',name,k,result['verdict'],failed,flush=True)
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('output',type=Path)
    p.add_argument('--jobs',type=int,choices=[1,2,3],default=1)
    p.add_argument('--review',action='store_true',help='rebuild transition models, check logs, rerun witnesses')
    a=p.parse_args()
    out=a.output.resolve()
    out.mkdir(parents=True,exist_ok=a.review)
    with ThreadPoolExecutor(a.jobs) as pool:
        cases=list(pool.map(lambda name:check(name,out/name,a.review),CASES))
    src=json.loads((out/'peak/setup.json').read_text())['source']
    assert all(json.loads((out/k/'setup.json').read_text())['source']==src for k in CASES)
    src['verification/quad/run.py']=digest(HERE/'run.py')
    versions={}
    for key,args in [('yosys',['yosys','-V']),('btormc',['btormc','--version']),('iverilog',['iverilog','-V'])]:
        versions[key]=subprocess.check_output(args,text=True,stderr=subprocess.STDOUT).splitlines()[0]
    summary=dict(sources=src,versions=versions,cases=cases)
    (out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')


if __name__=='__main__':
    if not __debug__:
        sys.exit('Assertions required')
    main()
