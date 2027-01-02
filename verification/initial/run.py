#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check fixed input sequences and entry to the SPI service contract at the actual gates."""
import argparse
import json
import lzma
from pathlib import Path
import re
import runpy
import subprocess
import sys

HERE = Path(__file__).resolve().parent
BUILD = runpy.run_path(str(HERE/'build.py'))
BRIDGE = runpy.run_path(str(HERE/'bridge.py'))
PERIOD = runpy.run_path(str(HERE/'period.py'))
SAT = runpy.run_path(str(HERE/'sat.py'))
STRESS = runpy.run_path(str(HERE/'stress.py'))
ROOT, CUT, sha = [BRIDGE[k] for k in ('ROOT','CUT','digest')]
EVIDENCE = ROOT/'evidence/v10'
FLAGS = ['-std=c++17','-Wall','-Wextra','-Werror','-O3']


def load(path):
    return json.loads(path.read_bytes())


def exercise(folder, key, trace, count, free, starts=1, capture=False, recurrent=False,
             reject=None, binfile=None):
    src=trace/'vectors.hex'
    assert len(src.read_text().splitlines())==count
    command=['./machine','machine.txt',str(src),str(count),str(int(free)),
             '1' if reject=='omission' else '0']
    if capture:
        command.append(str(CUT))
    if recurrent:
        assert capture
        command.append('observer.txt')
    result=subprocess.run(command,cwd=folder,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    log=result.stdout
    (folder/(key+'.log')).write_text(log)
    record=dict(vectors=sha(src),samples=count,upper_feedback_free=free)
    if reject:
        assert 'PASS ' not in log and result.returncode==(3 if recurrent else 2),log[-300:]
        if recurrent:
            assert 'ADDRESS 0\n' in log
            evidence='scratch access at cut'
        else:
            (cycle,bit,want,actual),=re.findall(r'UNRESOLVED cycle (\d+) bit (\d+) want (\d) set (\d)',log)
            assert (int(cycle),int(bit))=={'omission':(8216,20),'unconstrained_input':(39017,11)}[reject]
            assert actual=='2'
            evidence=dict(sample=int(cycle),bit=int(bit),want=int(want),possible=[0,1])
        print('PASS control',key,evidence,flush=True)
        return dict(record,control=reject,detected=evidence)
    assert result.returncode==0,log[-300:]
    match,=re.findall(r'^PASS (\d+) (\d+) (\d+) (\d+)$',log,re.M)
    assert list(map(int,match))==[count,24*count,4*count if free else 0,starts]
    banks=[list(map(int,v.split())) for v in re.findall(r'^BANK ([\d ]+)$',log,re.M)]
    assert len(banks)==6 and all(len(b)==6 and b[4]==0 for b in banks)
    record.update(bits=count*24,starts=starts,memory=banks)
    if recurrent:
        (prefix,period,end),=re.findall(r'^PERIOD (\d+) (\d+) (\d+)$',log,re.M)
        assert int(end)==int(prefix)+int(period)
        record['induction']=PERIOD['verify'](folder,binfile,int(prefix),int(period))
        packed=lzma.compress((folder/'orbit.bin').read_bytes())
        (folder/(key+'.xz')).write_bytes(packed)
    print('PASS',key,count,'samples',24*count,'bits',flush=True)
    return record


def scratch(out,field,raw):
    xs=field('soc.core[0].genblk1.cpu.cpuregs[17]')
    program=(out/'launch.bin').read_bytes()
    padded=raw.read_bytes().ljust(4096,b'\xa5')
    assert program==bytes(v>>j&1 for v in padded for j in range(8))
    first=BRIDGE['FIRE']-BRIDGE['GO']
    n=BRIDGE['N']
    with (out/'steps.bin').open('rb') as f:
        f.seek(first*n)
        state=f.read(n)
    try:
        STRESS['prove'](out,state,program,xs,corrupt=True)
    except AssertionError as error:
        assert error.args==(('issue',35),)
    else:
        raise AssertionError('corrupt scratch response did not change control flow')
    proof,mask=STRESS['prove'](out,state,program,xs)
    proof['corrupt_bit_0_detected_at']=35
    for name,value in [('start',state),('program',program),('invariant',mask)]:
        (out/('stress-'+name+'.bin')).write_bytes(value)
    (out/'x17.txt').write_text(' '.join(map(str,xs))+'\n')
    proof['counter']=sha(out/'x17.txt')
    proof['binary']=SAT['verify'](out,mask,state,program,xs)
    proof['solvers']={t:subprocess.check_output([t,'--version'],text=True).splitlines()[0]
                      for t in ('z3','yices-sat')}
    print('PASS scratch test initiation and step for all 32-bit iteration values',flush=True)
    return proof


def run(out,stage,netlist,proof,synthesis,monitor,common,activity,wait):
    out.mkdir(parents=True)
    machine=BUILD['compile_plan'](netlist,proof,out)
    source,meta,link=BRIDGE['inputs'](out,stage,synthesis/'capture',netlist)
    assert meta==machine['netlist']
    fields={}
    def field(name):
        if name not in fields:
            fields[name]=source(name)
        return fields[name]
    primitive=sha(synthesis/'capture/primitive.json')
    record,negative,boundary,compiler=replay(out,field,meta,link,primitive,monitor,common,activity,wait)
    pack=dict(machine=(out/'machine.txt').read_text(),fields=fields,traces={})
    for key,info in record.items():
        trace=monitor if key=='monitor' else common if key=='common' else (
            wait/key[5:] if key.startswith('wait-') else activity/key)
        row={'vectors':(trace/'vectors.hex').read_text()}
        assert sha(trace/'vectors.hex')==info['vectors']
        if key not in ('monitor','common'):
            row['workload']=load(trace/'workload.json')
        if key in ('expanded-peak','wait-expanded-peak'):
            raw=trace/('wait.bin' if key.startswith('wait-') else 'fast/host.bin')
            row['program']=raw.read_bytes().hex()
        pack['traces'][key]=row
    packed=json.dumps(pack,sort_keys=True,separators=(',',':')).encode()
    (out/'replay.json.xz').write_bytes(lzma.compress(packed,preset=4))
    record_results(out,machine,proof,record,negative,boundary,compiler)


def replay(out,field,meta,link,primitive,monitor,common,activity,wait):
    BRIDGE['observer'](field,out/'observer.txt')
    compiler=subprocess.check_output(['g++','--version'],text=True).splitlines()[0]
    subprocess.run(['g++',*FLAGS,str(HERE/'machine.cpp'),'-o','machine'],cwd=out,check=True)
    record={}
    negative={}
    mapped=load(EVIDENCE/'propagation/mapped.json')
    pair=load(EVIDENCE/'propagation/common.json')
    assert sha(monitor/'vectors.hex')==mapped['input']
    assert sha(common/'vectors.hex')==pair['v10']['vectors']
    for name,free in [('omission',False),('unconstrained_input',True)]:
        negative[name]=exercise(out,name,monitor,176792,free,reject=name)
    record['monitor']=exercise(out,'monitor',monitor,176792,False,starts=12)
    record['common']=exercise(out,'common',common,130327,True)
    boundary={}
    def service(key,trace,quiet):
        w=load(trace/'workload.json')
        assert w['mode']+'-'+w['profile']==key.removeprefix('wait-')
        assert w['vectors']==sha(trace/'vectors.hex')
        fast=w['mode']!='compatible'
        cut=key in ('expanded-peak','wait-expanded-peak')
        assert w['first']==18309 and w['bytes']==512
        boot=(trace/'wait.boot' if quiet else
              trace/('fast/enh4.boot' if fast else 'pair/enh2.boot')).read_bytes()
        lines=(trace/'vectors.hex').read_text().splitlines()
        assert len(boot)==8196 and len(lines)==w['samples']
        assert all(int(line,16)>>24==(65536+(value<<8))
                   for line,value in zip(lines[12:8208],boot,strict=True))
        if fast:
            segment=[int(line,16)>>24 for line in lines[:w['first']]]
            assert segment[:12]==[0]*6+[65536]*6 and segment[8208]==0x14000
            assert set(segment[8209:])=={0x14902}
            if quiet:
                assert sha(trace/'wait.boot')==w['boot']
            else:
                assert sha(trace/'fast/enh4.boot')==w['boot']
        if key=='expanded-peak':
            negative['scratch']=exercise(out,'scratch',trace,w['samples'],True,capture=True,
                                         recurrent=True,reject='scratch')
        record[key]=exercise(out,key,trace,w['samples'],True,capture=cut,recurrent=cut and quiet,
                             binfile=trace/'wait.bin' if quiet else None)
        if key=='expanded-peak':
            record[key]['induction']=scratch(out,field,trace/'fast/host.bin')
        if cut:
            boundary[key]=BRIDGE['check'](out,field,meta,link,primitive)
            print('PASS',key,'handoff',boundary[key]['unique_source_bits'],'state bits plus all private RAM',flush=True)
    for mode in ('compatible','reprogrammed','matched','expanded'):
        for profile in ('peak','reserve'):
            key=f'{mode}-{profile}'
            service(key,activity/key,False)
            if mode in ('matched','expanded'):
                service('wait-'+key,wait/key,True)
    assert boundary['expanded-peak']==boundary['wait-expanded-peak']
    return record,negative,boundary,compiler


def record_results(out,machine,proof,record,negative,boundary,compiler):
    hashes={str(p.relative_to(ROOT)):sha(p) for p in sorted([
        *HERE.glob('*.py'),HERE/'machine.cpp',BRIDGE['NETLIST']/'equiv4.py',
        BRIDGE['NETLIST']/'mapping.py',HERE.parent/'implementation/activity/idle.py'])}
    summary=dict(sources=hashes,compiler=compiler,flags=FLAGS,machine=machine,
                 replay=sha(out/'replay.json.xz'),orbit=sha(out/'wait-expanded-peak.xz'),
                 models=sha(proof),observer=sha(out/'observer.txt'),network=sha(out/'machine.txt'),
                 cases=record,negative=negative,boundary=boundary,
                 samples=sum(r['samples'] for r in record.values()),
                 observed_bits=sum(r['bits'] for r in record.values()))
    (out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    print('PASS',len(record),'sequences',summary['samples'],'samples',summary['observed_bits'],'bits')


def main():
    if not __debug__:
        sys.exit('Enable assertions.')
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('layout','netlist_proof','monitor','common','activity','wait','out'):
        p.add_argument(key,type=lambda f:Path(f).resolve())
    a=p.parse_args()
    stage=a.layout/'runs/wokwi'
    final=stage/'final'
    netlist,=stage.glob('*-openroad-fillinsertion')
    for kind,pattern in [('nl','*.nl.v'),('def','*.def')]:
        x,=netlist.glob(pattern)
        y,=(final/kind).glob(pattern)
        assert sha(x)==sha(y)
    proof=a.netlist_proof/'physical.json'
    assert load(a.netlist_proof/'cec/proof.json')['models']==sha(proof)
    run(a.out,stage,netlist,proof,a.netlist_proof,a.monitor,a.common,a.activity,a.wait)


if __name__=='__main__':
    main()
