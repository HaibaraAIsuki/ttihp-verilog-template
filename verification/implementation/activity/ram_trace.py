#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Relate individual macro power estimates to matching RTL and routed memory accesses."""
import argparse
from collections import Counter
import hashlib
import json
import lzma
import math
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
E = ROOT/'evidence/v10'
MODEL = ROOT/'verification/v10/monitor/golden.sv'
CHANNELS = ('program','scratch','PPE0','PPE1','PPE2','PPE3')
PROFILES = ('peak','reserve')
MODES = {'release': ('release','strong'), 'selected': ('compatible','reprogrammed','matched','expanded')}


def sha(path):
    with path.open('rb') as fd:
        return hashlib.file_digest(fd,'sha256').hexdigest()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def load(p):
    return json.loads(p.read_bytes())


def sources():
    return {str(p.relative_to(ROOT)):sha(p)
            for p in (MODEL, HERE/'ram_monitor.sv', HERE/'ram_events.cpp')}


def keys(layout):
    for mode in MODES[layout]:
        for side in PROFILES:
            key = mode+'-'+side
            yield key,'activity/'+key
            if mode in ('strong','matched','expanded'):
                yield 'wait-'+key,'idle/'+key+'-8'


def macro_names(old):
    return ['soc.program_ram.genblk1.mb','soc.'+('genblk3' if old else 'scratch')+'.data0.genblk2.mb',
            *(f'soc.engine[{i}].genblk1.p.sram' for i in range(4))]


def macro_powers(src,record,old):
    # Reopen the complete post-annotation table rather than matching a substring.
    result = {}
    tables = re.findall(r'^INSTANCES (\d+)\n(.*?)^ENDINSTANCES$',src.read_text(),re.M|re.S)
    assert len(tables)==2
    count,data=tables[1]
    body=data.partition('---\n')[2]
    table=record['instance_sums'][1]
    assert int(count)==table['count']==len(body.splitlines()) and digest(body.encode())==table['table']
    names=macro_names(old)
    for line in body.splitlines():
        _,_,_,power,cell=line.split()
        name=cell.replace('\\','')
        if name in names:
            assert name not in result
            result[name]=float(power)
    assert set(result)==set(names)
    return dict(zip(CHANNELS,[result[k] for k in names],strict=True))


def rtl(temp,project,old):
    design=sorted((project/'src').glob('*.v'))
    expected=load(E/'performance'/('pair' if old else 'full')/'measurements.json')['rtl']
    assert expected=={f.name:sha(f) for f in design}
    subprocess.run(['iverilog','-g2012','-s','model','-s','ram_monitor','-DSIM','-DPPE_PORTABLE_RAM',
                    *(['-DPAIR'] if old else []),'-o','model.vvp',*design,MODEL,HERE/'ram_monitor.sv'],
                   cwd=temp,check=True)


def decode(temp,w,raw):
    assert digest(raw)==w['vectors']
    rows=raw.splitlines()
    assert len(rows)==w['samples'] and all(len(row)==11 for row in rows)
    stim=b''.join(x[:1]+b' '+x[1:3]+b' '+x[3:5]+b'\n' for x in rows)
    assert digest(stim)==w['input']
    (temp/'sequence.txt').write_bytes(stim)
    out=subprocess.check_output(['vvp','-N','model.vvp',f"+FIRST={w['first']}",f"+COUNT={w['active_cycles']}"],
                                text=True,cwd=temp)
    assert f"Reference samples {w['samples']}" in out
    assert [s.lower() for s in (temp/'levels.txt').read_bytes().splitlines()]==[s[5:].lower() for s in rows]
    result=b''.join(struct.pack('<6H',*(int(v,16) for v in s.split()))
                    for s in (temp/'events.txt').read_text().splitlines())
    assert len(result)==12*w['active_cycles']
    return result


def scan(temp,folder,r):
    f=folder/'activity.vcd.gz'
    assert sha(f)==r['vcd']
    w=r['workload']
    assert r['first_ps']==w['first']*20000-1 and r['last_ps']==w['samples']*20000
    with subprocess.Popen(['gzip','-cd',f],stdout=subprocess.PIPE) as pipe:
        gate=subprocess.check_output([temp/'ram',str(r['first_ps']),str(w['active_cycles'])],stdin=pipe.stdout)
        assert pipe.wait()==0
    assert len(gate)==12*w['active_cycles']
    return gate


def counts(data,work):
    assert len(data)==12*work['active_cycles']
    columns=zip(*struct.iter_unpack('<6H',data))
    stats={}
    for i,(key,events) in enumerate(zip(CHANNELS,columns,strict=True)):
        extent=(1024,512,256,256,256,256)[i]
        counter=Counter(events)
        assert all(v==0 or (v>>14 in (1,2) and v&0x3fff<extent) for v in counter)
        active=[v&0x3fff for v in events if v]
        writes=sum(n for v,n in counter.items() if v>>14==2)
        if i==1:
            if work.get('shift_count'):
                assert not active
            else:
                assert writes>1000 and len(active)>2000 and len(set(active))==512
        else:
            assert not writes and active
        if i>=2:
            lane=i-2
            if lane<2 or work['mode'] in ('matched','expanded','reprogrammed'):
                limit=work['addresses'][lane]
                assert [x for x in active if x>=128]==[128+(31*j+3*lane)%limit for j in range(128)]
        stats[key]=dict(read=len(active)-writes,write=writes,enabled=len(active),distinct=len(set(active)))
    return stats


def capture(args,layout):
    old=layout=='release'
    program=args.reference if old else ROOT
    normal,idle,regular,wait,out=map(Path.resolve,args.capture)
    out.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory() as build:
        temp=Path(build)
        rtl(temp,program,old)
        subprocess.run(['c++','-std=c++17','-O3','-Wall','-Wextra','-Werror',HERE/'ram_events.cpp',
                        '-o',temp/'ram'],check=True)
        for key,tag in keys(layout):
            if args.case and key not in args.case:
                continue
            folder=(idle if key.startswith('wait-') else normal)/key.removeprefix('wait-')
            r=load(folder/'typ.json')
            w=r['workload']
            assert key==('wait-' if w.get('shift_count') else '')+w['mode']+'-'+w['profile']
            inputs=(wait if key.startswith('wait-') else regular)/key.removeprefix('wait-')
            ref=decode(temp,w,(inputs/'vectors.hex').read_bytes())
            gate=scan(temp,folder,r)
            assert ref==gate,key
            values=counts(gate,w)
            powers={}
            for corner in ('typ','slow','fast'):
                c=load(folder/(corner+'.json'))
                assert c['vcd']==r['vcd'] and c['workload']==w
                powers[corner]=macro_powers(folder/(corner+'.log'),c,old)
            summary=dict(layout=layout,tag=tag,vcd=r['vcd'],inputs=w['vectors'],sources=sources(),
                         events=digest(gate),counts=values,power_W=powers)
            (out/(key+'.xz')).write_bytes(lzma.compress(gate))
            (out/(key+'.json')).write_text(json.dumps(summary,indent=2)+'\n')
            print('PASS',layout,key,w['active_cycles'],[v['enabled'] for v in values.values()],flush=True)


def review(layout,source):
    data={}
    for key,tag in keys(layout):
        r=load(source/(key+'.json'))
        events=lzma.decompress((source/(key+'.xz')).read_bytes())
        assert r['layout']==layout and r['tag']==tag and r['sources']==sources()
        assert digest(events)==r['events'] and set(r['power_W'])=={'typ','fast','slow'}
        for corner,power in r['power_W'].items():
            a=load(E/'physical'/layout/(tag+'-'+corner+'.json'))
            assert r['vcd']==a['vcd'] and r['inputs']==a['workload']['vectors']
            assert set(power)==set(CHANNELS) and min(power.values())>0
            assert math.isclose(math.fsum(power.values()),a['power_W']['Macro'][1][3],rel_tol=1e-6)
        assert r['counts']==counts(events,a['workload'])
        data[key]=list(struct.iter_unpack('<6H',events))
        print('PASS',key,len(data[key]),[r['counts'][s]['enabled'] for s in CHANNELS])
        if key.startswith('wait-'):
            other=data[key[5:]]
            assert all(v[2:]==u[2:] for v,u in zip(data[key],other,strict=True))
    return data


def replay(reference, release_only):
    """Rebuild the RTL side from the exact archived input words and compare every access."""
    archive=E/'propagation/service.hex.xz'
    pins=load(E/'propagation/service.json')
    assert sha(archive)==pins['archive']
    with tempfile.TemporaryDirectory() as output, lzma.open(archive,'rb') as stream:
        root=Path(output)
        for name,source in [('release',reference),('selected',None if release_only else ROOT)]:
            if source is not None:
                (root/name).mkdir()
                rtl(root/name,source.resolve(),name=='release')
        for side in PROFILES:
            for mode in ('release','compatible','reprogrammed','strong','matched','expanded'):
                layout='release' if mode in MODES['release'] else 'selected'
                key=mode+'-'+side
                for prefix in (('','wait-') if mode in ('strong','matched','expanded') else ('',)):
                    # Absent source trees still consume the exact archive segment.
                    folder=root/layout
                    name=prefix+key
                    tag=dict(keys(layout))[name]
                    desc=E/'physical'/layout/(tag+'-typ.json')
                    cycles=pins[side]['service']
                    lead=pins[side]['unchanged_wait_outputs']['matched']-cycles['matched']['cycles']
                    size=lead+cycles[mode]['cycles']
                    if mode=='strong':
                        size=pins[side]['unchanged_wait_outputs']['strong']
                    raw=stream.read(12*size)
                    assert len(raw)==12*size
                    if not folder.exists():
                        continue
                    w=load(desc)['workload']
                    assert size==w['samples'] and digest(raw)==w['vectors']
                    events=decode(folder,w,raw)
                    assert events==lzma.decompress((E/'ram'/layout/(name+'.xz')).read_bytes())
                    print('PASS RTL',name,'and six post-route SRAM streams',flush=True)
        assert not stream.read(1)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--capture',nargs=5,type=Path,metavar=('POWER','IDLE','NORMAL_STIMULI','WAIT_STIMULI','OUT'))
    ap.add_argument('--reference',type=Path,help='use 31c4024 RTL for a release capture')
    ap.add_argument('--replay',action='store_true',help='repeat RTL simulations using archived vectors')
    ap.add_argument('--case',action='append',help='specific case to capture')
    ap.add_argument('--release',action='store_true',help='review only the 2+2 records')
    args=ap.parse_args()
    if args.capture:
        assert not args.replay and not args.release
        layout='release' if args.reference else 'selected'
        if args.reference:
            args.reference=args.reference.resolve()
        assert not args.case or set(args.case)<=dict(keys(layout)).keys()
        capture(args,layout)
        return
    assert not args.case and (not args.reference or args.replay)
    if args.replay:
        assert not args.release or args.reference
        replay(args.reference,args.release)
    ref=review('release',E/'ram/release')
    if args.release:
        return
    new=review('selected',E/'ram/selected')
    for side in PROFILES:
        # Same ordinary program and clock schedule, including the CPU workload.
        assert ref['release-'+side]==new['compatible-'+side]
        for prefix in ('','wait-'):
            x=ref[prefix+'strong-'+side]
            y=new[prefix+'matched-'+side]
            z=new[prefix+'expanded-'+side]
            for a,b,c in zip(x,y,z,strict=True):
                assert a[1:4]==b[1:4] and a[0]>>14==b[0]>>14
                assert b[:4]==c[:4]
    print('PASS program and address-range controls and six-SRAM activity comparison')


if __name__=='__main__':
    if not __debug__:
        sys.exit('Enable assertions.')
    main()
