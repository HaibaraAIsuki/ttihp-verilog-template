#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Replay three sets of ACZ702 measurements and optionally rerun the smoke RTL."""
import argparse
import csv
import functools
import hashlib
import io
import json
import lzma
from pathlib import Path as P
import struct
import subprocess
import tempfile

if not __debug__:
    raise SystemExit('Assertions required')
HERE=P(__file__).resolve().parent
ROOT=HERE.parents[2]
ARCHIVE=ROOT/'evidence/v10/performance'
table=[int(x,16)&255 for x in (ROOT/'programs/v10/rom.hex').read_text().split()]
assert len(table)==128 and table[:4]==[85,170,0,255]

def sha(data):
    return hashlib.sha256(data).hexdigest()

def addr(q,i,seed):
    return (31*q+3*i+seed+(q>>17)*(2*i+1))%(128 if mode=='full' or i<2 else 4)

def unpack(request):
    raw=bytes.fromhex(request)[::-1]
    assert len(raw)==20
    layout=[]
    for b in range(4):
        v=int.from_bytes(raw[4*b:4*b+4],'little')
        layout.append((v&15,(v>>4)&15,(v>>8)&255,(v>>16)&511,(v>>25)&127))
    assert raw[16] in range(7,22) and int.from_bytes(raw[18:20],'little')>>4==0x5d2
    return raw[16],raw[17],raw[18]&15,layout
@functools.lru_cache(None)
def signature(power,seed,mode):
    data=' '.join(map(lambda v:f'{v:x}',table))+f'\n{power} {seed}\n'
    fields=subprocess.check_output([oracle,mode],input=data,text=True).split()
    return list(map(lambda x:int(x,16),fields))
def cycles(n,layout,seed):
    # Phase repeats after 65536 groups. The preamble toggles every 128.
    total=[0]*4;high=[0]*4
    base=0;joints=0
    for block in range(min(256,(n+255)//256)):
        replicas=n//65536 if n>=65536 else 1
        reps=min(n,256)*replicas
        finish=[];windows=[]
        for i,(lo,hi,f,lead,skew) in enumerate(layout):
            phase=(block+seed+skew)&255
            edges=[((k+1)//2)*lo+(k//2)*hi+((phase+k*f)//256) for k in range(65)]
            assert len(edges)==65 and all(v>u for u,v in zip(edges,edges[1:]))
            high[i]+=reps*sum(edges[2*j]-edges[2*j-1] for j in range(1,33))
            total[i]+=reps*edges[64]
            finish.append(lead+edges[64])
            windows.append(set(lead+edges[k] for k in range(49,64,2)))
        base+=(max(finish)+43)*reps
        joints+=len(set.intersection(*windows))*reps
    elapsed=base+(n//2 if n>=256 else 0)+(n//2 if n>=131072 else 0)
    return total,high,elapsed,joints
def decode(label,req,report,pi=None):
    raw=bytes.fromhex(report)
    assert len(raw)==320 and raw[32:52]==bytes.fromhex(req)[::-1]
    power,seed,inject,p=unpack(req)
    a=struct.unpack('<80I',raw)
    magic,target,n,ov,shared,elapsed,bad,early=a[:8]
    assert magic==0xb6010424 and n==target==1<<power and a[13]==0x02000051,(label,a[:16])
    totals,high,ticks,joints=cycles(n,p,seed)
    assert elapsed==ticks and a[14]==elapsed+73741 and a[15]==ticks-34*n-(n//2 if n>=131072 else 0),(label,ticks,a[:16])
    assert 0<=ov<=n and 0<=shared<=joints and 0<=bad<=early<=n
    if not bad:assert shared==joints and ov==n,(label,ov,n,shared,joints)
    gold=signature(power,seed,mode)
    rec=dict(name=label,groups=n,seed=seed,inject=inject,overlap=ov,all_rise_OE=shared,
             common_data_rises=joints,elapsed_ticks=elapsed,selected_ticks=a[15],duration_ticks=a[14],
             bad_groups=bad,conservative_bad=early)
    if pi:
        wall,lag,samples,*flips=pi
        assert len(flips)==4 and wall>=lag and samples>0
        assert wall+30000>=a[14]*20 and wall-a[14]*20<max(10000000,wall//25),(label,wall,a[14])
        rec.update(wall_ns=wall,last_poll_gap_ns=lag,pi_snapshots=samples,pi_changes=flips,
                   effective_clock_MHz=round(a[14]*1000/wall,6))
    lanes=[]
    for i in range(4):
        w=a[16+16*i:32+16*i]
        err,rawerr,paderr,pre,post,oe,cmd,rel,sig,first,firstdata,last,pulses,t,hi,extra=w
        lo_base,hi_base,f,lead,skew=p[i]
        assert (pulses,t,hi)==(32*n,totals[i],high[i]),(label,i,pulses,t,hi,totals[i],high[i])
        assert max(rawerr,paderr,post,oe,cmd,rel)<=err<=min(n,rawerr+paderr+post+oe+cmd+rel)
        assert pre<=n
        assert (first==0xffffffff)==(err==0)
        last_byte=table[addr(n-1,i,seed)]
        assert last>>24==last_byte
        if not err:
            expect=(last_byte<<24)|(255<<16)|(last_byte*257)
            assert last==expect and sig==gold[i] and not firstdata and not extra,(label,i,hex(sig),hex(gold[i]))
        else:
            assert first<n and (extra>>24)==addr(first,i,seed) and (extra&0x7b)
            assert firstdata>>24==table[addr(first,i,seed)]^(1 if (inject>>i)&1 and first==13 else 0)
        if inject:
            assert sig==gold[i] and ((err,first)==(1,13) if (inject>>i)&1 else not err)
        lanes.append(dict(lane=i,low=lo_base,high=hi_base,fraction=f,lead=lead,phase_offset=skew,
                 rate_MHz=round(50*pulses/t,9),duty=round(hi/t,7),pulses=pulses,bit_ticks=t,high_ticks=hi,
                 bad=err,dut_bad=rawerr,pad_bad=paderr,pre20_bad=pre,post20_bad=post,oe_bad=oe,
                 early_drive=cmd,late_release=rel,signature=f'{sig:08x}',reference=f'{gold[i]:08x}',
                 first_bad=first if err else None,first_evidence=f'{firstdata:08x}',extra=f'{extra:08x}',last=f'{last:08x}'))
    assert max(x['bad'] for x in lanes)<=bad<=sum(x['bad'] for x in lanes)
    assert max(x['pre20_bad'] for x in lanes)<=early<=bad+sum(x['pre20_bad'] for x in lanes)
    rec['lanes']=lanes
    return rec

def check_capture(data,record):
    # Physical IOBUF.O, one byte per lane per group, drained twice.
    assert len(data)==record['groups']*4==65536
    bad=[0]*4
    covered=[set() for _ in range(4)]
    for q in range(record['groups']):
        for i,lane in enumerate(record['lanes']):
            a=addr(q,i,record['seed'])
            covered[i].add(a)
            byte=data[q*4+i]
            if byte!=table[a]:
                bad[i]+=1
                assert q>=lane['first_bad']
            if q==lane['first_bad']:
                assert byte==int(lane['first_evidence'],16)&255
    assert list(map(len,covered))==([128]*4 if mode=='full' else [128,128,4,4])
    assert bad==[v['pad_bad'] for v in record['lanes']]
    assert list(data[-4:])==[int(v['last'],16)&255 for v in record['lanes']]
    assert bool(sum(bad))==bool(record['bad_groups'])==record['name'].endswith('fail')

def check_smoke(records,forms,decoded):
    # Retain the data discrepancy on the deliberate overspeed control.
    sim=iter(csv.DictReader(io.StringIO(decoded.decode())))
    for row,form in zip(records,forms,strict=True):
        name,_,report,_,model=form
        diff=[k for k,(a,b) in enumerate(zip(bytes.fromhex(report),bytes.fromhex(model),strict=True)) if a!=b]
        assert diff==([160,161,162,163,172] if name=='fast' else [])
        if diff:
            assert row['groups']==row['bad_groups']==128
        bad=[0]*4
        missing=[0]*4
        for q in range(row['groups']):
            for i in range(4):
                sample=next(sim)
                assert (sample['test'],int(sample['group']),int(sample['lane']))==(name,q,i)
                a=addr(q,i,row['seed'])
                assert int(sample['word'],16)==(3<<16)+a
                want=table[a]^int(bool(row['inject']&(1<<i)) and q==13)
                bad[i]+=int(sample['data'],16)!=want
                missing[i]+=int(sample['drive'],16)!=255
        assert bad==[v['pad_bad'] for v in row['lanes']]
        assert missing==[v['oe_bad'] for v in row['lanes']]
    assert next(sim,None) is None

def wrapper():
    text=(HERE/'board.v').read_text()
    if mode=='full':
        # Only the external address stimulus differs across V10 experiments.
        text=text.replace("(L<2) ? rawaddr : (rawaddr & 7'h03)", "rawaddr")
    return text.encode()

def simulate(path,book,rtl,decoded):
    path.mkdir()
    (path/'board.v').write_bytes(wrapper())
    forms=book['sets']['smoke']
    (path/'requests.txt').write_text(''.join(f'{name} {req}\n' for name,req,*_ in forms))
    boot=path.parent/'images'/('pair/enh2.boot' if mode=='pair' else 'fast/enh4.boot')
    assert sha(boot.read_bytes())==book['boot_sha256']
    (path/'boot.hex').write_text(''.join(f'{v:02x}\n' for v in boot.read_bytes()))
    (path/'table.hex').write_text(''.join(f'{v:02x}\n' for v in table))
    subprocess.run(['iverilog','-g2012','-DSIM','-DPPE_PORTABLE_RAM','-s','tb',
                    '-o','smoke.vvp',*(rtl/name for name in sorted(book['rtl'])),
                    'board.v',HERE/'buffer.sv'],cwd=path,check=True)
    log=subprocess.check_output(['vvp','-N','smoke.vvp','+file=requests.txt'],cwd=path,text=True)
    assert [s for s in log.splitlines() if s.startswith('DATA ')]==[
        f'DATA {name} {report}' for name,req,_,pi,report in forms]
    assert (path/'simulated3.csv').read_bytes()==decoded
    print(mode,'RTL reproduced 8 archived reports and 4096 data/enable samples')

def read_mode(tmp,reference,rerun):
    src=ARCHIVE/mode
    book=json.loads((src/'measurements.json').read_text())
    assert sha(wrapper())==book['wrapper_sha256']
    assert book['clock_hz']==50000000 and len(book['rtl'])==11
    rtl=reference/'src' if mode=='pair' and reference else ROOT/'src'
    if mode!='pair' or reference:
        for name,signature in book['rtl'].items():
            assert sha((rtl/name).read_bytes())==signature,name
    pad=io.BytesIO(lzma.decompress((src/'pad.xz').read_bytes()))
    smoke=lzma.decompress((src/'simulation.xz').read_bytes())
    sets={}
    for key,forms in book['sets'].items():
        sets[key]=rows=[decode(name,req,out,pi) for name,req,out,pi,*_ in forms]
        assert len(set(r['name'] for r in rows))==len(rows)
        if key=='capture':
            for form,row in zip(forms,rows,strict=True):
                data=pad.read(65536)
                assert sha(data)==form[-1]
                check_capture(data,row)
        elif key=='smoke':
            assert len(rows)==8
            check_smoke(rows,forms,smoke)
        elif key=='negative':
            assert [r['inject'] for r in rows]==list(range(1,16))
            assert all(r['bad_groups']==1 for r in rows)
    assert not pad.read()
    for key,length,old,new in [('grid',36,(14,9),(23,17)),('corners',40,(1,1),(5,4))]:
        assert len(sets[key])==length
        totals=tuple(sum(not r[k] for r in sets[key]) for k in ('bad_groups','conservative_bad'))
        assert totals==(old if mode=='pair' else new)
    if rerun and (mode!='pair' or reference):
        simulate(tmp/mode,book,rtl,smoke)
    print(mode, sum(map(len,sets.values())), 'reports, verified',len(sets['capture'])*65536,'pad bytes')
    return sets

def comparison(books):
    for profile in ('peak','reserve'):
        logs={k:[r for i in range(4) for r in b[profile+str(i)]] for k,b in books.items()}
        # Fixed recipe replay, down to the address, start offset and clock waveform.
        replay=books['matched']['common'+profile+'0']
        for a,b in zip(logs['pair'][:4],replay,strict=True):
            assert a['bad_groups']==b['bad_groups']==0
            # Compare every sampled result. The two upgraded lanes now
            # deliver even the earlier sample at the old 7/4 setting.
            timing={'wall_ns','last_poll_gap_ns','pi_snapshots','pi_changes','effective_clock_MHz'}
            common=lambda row:{k:v for k,v in row.items() if k not in timing and k!='lanes'}
            assert common(a)==common(b),(profile,a['name'])
            for i,(x,y) in enumerate(zip(a['lanes'],b['lanes'],strict=True)):
                if profile=='peak' and i>=2:
                    assert x['pre20_bad']==a['groups']//2 and y['pre20_bad']==0
                    assert dict(x,pre20_bad=0)==y
                else:
                    assert x==y
        print(profile,'identical stimulus, 32 MiB on both builds, same nominal results and ticks')
        old=None
        for k,records in logs.items():
            assert len(records)==16
            for idx,r in enumerate(records):
                assert r['name']==profile+str(idx)
                assert r['groups']==r['overlap']==2**21 and not r['bad_groups'] and not r['inject']
                assert r['conservative_bad']==(2**21 if profile=='peak' else 0)
                assert r['seed']==logs['pair'][idx]['seed']
                for i,lane in enumerate(r['lanes']):
                    p=logs['pair'][idx]['lanes'][i]
                    assert lane['phase_offset']==p['phase_offset'] and lane['fraction']==0
                    assert (lane['low'],lane['high'])==(
                        ((7,4) if profile=='peak' else (7,5)) if k=='pair' and i>=2
                        else ((5,4) if profile=='peak' else (6,4)))
                    if k=='matched':
                        assert lane['signature']==p['signature']
                        shift=(50 if profile=='peak' else 49) if i<2 else 0
                        assert lane['lead']==p['lead']-shift
            ticks=sum(r['elapsed_ticks'] for r in records)
            ns=sum(r['wall_ns'] for r in records)
            size=4*sum(r['groups'] for r in records)
            assert size==128*2**20
            if old is None:
                old=ticks
            print(f'{profile:8} {k:7} {size} bytes, {ticks} ticks, {50e6*size/ticks:.3f} B/s, '
                  f'{100*(old/ticks-1):+.3f}%, Pi wall {1e9*size/ns:.3f} B/s')

def main():
    global oracle,mode
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--simulate',action='store_true',help='rerun V10 RTL smoke (also 2+2 with --reference)')
    ap.add_argument('--reference',type=P,help='31c4024 source checkout containing src/')
    args=ap.parse_args()
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp=P(tmpdir)
        oracle=tmp/'oracle'
        subprocess.run(['cc','-O3','-Wall','-Werror',HERE/'oracle.c','-o',oracle],check=True)
        if args.simulate:
            subprocess.run(['python3','-IB',ROOT/'programs/v10/build.py','--with-pair',tmp/'images'],
                           stdout=subprocess.DEVNULL,check=True)
        books={}
        for mode in ('pair','full','matched'):
            books[mode]=read_mode(tmp,args.reference.resolve() if args.reference else None,args.simulate)
        comparison(books)

if __name__=='__main__':
    main()
