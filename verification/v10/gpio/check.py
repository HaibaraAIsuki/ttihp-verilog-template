#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Decode the externally clocked ACZ702 link at both sample points."""
import csv
import hashlib
import io
import json
import lzma
from pathlib import Path
import re
import statistics

if not __debug__:
    raise SystemExit('Assertions required')
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
ARCHIVE=ROOT/'evidence/v10/gpio'
meta=json.loads((ARCHIVE/'manifest.json').read_text())
pins=meta['pins']
assert len(pins)==len(set(pins.values()))==24


def rows(name,key):
    raw=lzma.decompress((ARCHIVE/f'{name}-{key}.csv.xz').read_bytes())
    assert hashlib.sha256(raw).hexdigest()==meta['records'][name][key]
    yield from csv.DictReader(io.StringIO(raw.decode()))


p={k:[1<<pins[f'{k}[{i}]'] for i in range(8)] for k in ['ui','uo','uio']}
allwired=sum(p['ui']+p['uo']+p['uio'])
rx=p['uio'][4:]
rail=p['ui']+p['uio'][:4]
cs=rail[::3];ck=rail[1::3];tx=rail[2::3]
sck=sum(ck)
bias=rx[2]+rx[3]
released=sum(cs)+bias
ref=[int(s,16)&255 for s in (ROOT/'programs/v10/rom.hex').read_text().split()]
assert ref[:4]==[85,170,0,255] and len(ref)==128
def hx(x):return int(x,16)

def run(name):
    legacy=name=='c1'
    log='\n'.join(meta['records'][name]['pages'])
    assert 'LOAD bad=1 payload=41 CRC=61' in log and 'LOAD bad=0 payload=41 CRC=51' in log
    links=[a.split()[1:] for a in log.splitlines() if a.startswith('LINK ')]
    assert len(links)==16
    for i,(idx,ui,uo,io) in enumerate(links):
        assert int(idx)==i and hx(ui)==8+(i%8)+16*(i//8)
        assert hx(uo)==(1<<(i%8))^(255 if i>=8 else 0) and hx(io)==255^hx(uo)
    hold,rounds,n=map(int,re.search(r'MODE hold_ns=(\d+) rounds=(\d+) address_frames=(\d+)',log).groups())
    assert n==(128*rounds if rounds else 4)
    a=bytes.fromhex(next(line[6:] for line in log.splitlines() if line.startswith('PAGES ')))
    assert len(a)==28 and a[:2]==bytes((0xd2,0))
    joint,clocks,overlap,*bits=[int.from_bytes(a[x:x+3],'little') for x in range(2,23,3)]
    mn=int.from_bytes(a[23:25],'little')
    mx=int.from_bytes(a[25:28],'little')
    assert 0<mn<=mx
    elapsed=int(re.search(r' ns=(\d+) errors=0',log).group(1))
    signals=rows(name,'sample')
    hits=[0]*4
    coverage=[set() for _ in range(4)]
    prev=edges=allfour=negative=complete=0
    example=None
    periods=[]
    for f,x in enumerate(rows(name,'frames')):
        assert int(x['frame'])==f and f<n+18
        q,mask,count,r=(f%128,15,32,f//128) if f<n else ((f-n,f-n,32,0) if f<n+16 else ((19,0,21,0) if f==n+16 else (33,15,32,0)))
        assert (int(x['q']),hx(x['valid']),int(x['n']))==(q,mask,count)
        assert hx(x['release']) & allwired == released
        start,stop=int(x['selected_ns']),int(x['deselected_ns'])
        assert prev<start<stop<elapsed
        prev=start;prior_rise=None
        cmd=[0]*4;reply=[0]*4
        for e in range(count):
            sample=next(signals)
            assert (int(sample['frame']),int(sample['edge']))==(f,e)
            t0,t1=int(sample['before_ns']),int(sample['high_ns'])
            assert prev<t0<t1<stop
            if prior_rise is not None:periods.append(t0-prior_rise)
            prior_rise=t0
            prev=t1
            v=hx(sample['before_gpio'])&allwired
            w=hx(sample['high_gpio'])&allwired
            assert (v&(sck+sum(cs)+sum(p['uo'])))==0 and w==v+sck,(f,e,v,w)
            if e<24:
                assert v&sum(rx)==bias
                for i in range(4):cmd[i]=(cmd[i]<<1)+bool(v&tx[i])
            else:
                assert v&sum(tx)==0
                for i in range(4):reply[i]=(reply[i]<<1)+bool(v&rx[i])
        prev=stop;edges+=count
        if count==32:
            complete+=1
            allfour+=mask==15
        for i in range(4):
            addr=(31*q+3*i+r*(7+2*i))%(4 if legacy and i>=2 else 128) if mask&(1<<i) else (256 if q%2 else 128)
            msg=(3<<16)|addr
            assert cmd[i]==msg>>(24-min(count,24)) and hx(x[f'cmd{i}'])==msg
            if count==32:
                # Decode from the actual shifted address, separately from host expectations.
                addr=cmd[i]&65535
                valid=addr<(4 if legacy and i>=2 else 128)
                want=ref[addr] if valid else (255 if i>=2 else 0)
                assert reply[i]==want==hx(x[f'lo{i}'])==hx(x[f'hi{i}'])==hx(x[f'want{i}']),(f,i,reply[i],want)
                if valid:
                    hits[i]+=1
                    coverage[i].add(addr)
                else:negative+=1
        if f==0:example={'addr':[x&65535 for x in cmd],'data':[f'{x:02x}' for x in reply]}
    assert next(signals,None) is None and f+1==n+18 and complete==n+17
    assert allfour==overlap==n+2 and joint==8*allfour and clocks==edges==32*complete+21
    assert bits==[8*h for h in hits] and hits==[n+9]*4 and negative==32
    assert [len(c) for c in coverage]==([128,128,4,4] if legacy else [128]*4)
    return dict(name=name,hold_ns=hold,rounds=rounds,group_frames=complete,abort=1,
        valid_bytes=sum(hits),valid_per_lane=hits,negative_slots=negative,distinct_addresses=[len(c) for c in coverage],
        overlap_frames=overlap,overlap_edges=joint,edges=edges,samples=edges*2,lane_OE_edges=bits,flags=a[1],
        min_ticks=mn,max_ticks=mx,median_period_ns=statistics.median(periods),
        mean_period_ns=round(statistics.mean(periods),2),duration_ns=elapsed,
        valid_bytes_per_s=round(sum(hits)*1e9/elapsed,1),example=example)

def stagger(name):
    log='\n'.join(meta['records'][name]['pages'])
    assert "errors=0" in log
    pages=bytes.fromhex(next(line[6:] for line in log.splitlines() if line.startswith('PAGES ')))
    assert len(pages)==28 and pages[:2]==bytes((0xd2,0))
    joint,clocks,overlap,*bits=[int.from_bytes(pages[x:x+3],'little') for x in range(2,23,3)]
    assert joint==clocks==0 and overlap==128 and bits==[1024]*4
    stream=rows(name,'sample')
    tails=[0]*4;changes=[0]*4;prev=0;coverage=[set() for _ in range(4)];first=set();last=set()
    for f,row in enumerate(rows(name,'frames')):
        assert int(row['frame'])==f and hx(row['release'])&allwired==released
        assert prev<int(row['selected_ns'])
        prev=int(row['selected_ns'])
        cmd=[0]*4;got=[0]*4;total=[0]*4;mosi=0;settled=[False]*4
        for j in range(128):
            ev=next(stream)
            assert (int(ev['frame']),int(ev['event']))==(f,j)
            v=hx(ev['before_gpio'])&allwired
            w=hx(ev['high_gpio'])&allwired
            assert v&(sck+sum(cs)+sum(p['uo']))==0 and w&sck in ck
            lane=ck.index(w&sck)
            if j==0:first.add(lane)
            if j==127:last.add(lane)
            assert lane==int(ev['lane'])
            delta=w^v^ck[lane]
            if delta:
                # A completed line can settle to the passive bias during
                # a later transaction on another lane. No active line may change.
                other=rx.index(delta)
                assert other!=lane and total[other]==32 and (w&delta)==(released&delta) and v&delta!=w&delta
                changes[other]+=1
            # Verify every MISO in both snapshots, including lanes whose
            # own clock did not move. Treat any reassertion as a failure.
            for a,nedge in enumerate(total):
                idle=int(a>=2)
                for level_word in (v,w):
                    bit=int(bool(level_word&rx[a]))
                    if nedge<24: assert bit==idle
                    elif nedge<32:
                        assert cmd[a]>>16==3
                        assert bit==(ref[cmd[a]&65535]>>(31-nedge))&1,(f,j,a,nedge,bit)
                    elif bit==idle:settled[a]=True
                    else:
                        assert not settled[a] and bit==(got[a]&1)
                        tails[a]+=1
            n=total[lane];assert n==int(ev['bit'])
            total[lane]+=1
            t,u=int(ev['before_ns']),int(ev['high_ns'])
            assert prev<t<u<int(row['deselected_ns'])
            prev=u
            assert ((v^mosi)&sum(tx)) in (0,tx[lane])
            mosi=v&sum(tx)
            level=bool(v&rx[lane])
            if n<24:
                cmd[lane]=2*cmd[lane]+bool(mosi&tx[lane])
                assert level==(lane>=2)
            else:
                assert not mosi&tx[lane]
                got[lane]=2*got[lane]+level
        assert total==[32]*4
        prev=int(row['deselected_ns'])
        for i in range(4):
            addr=cmd[i]&65535
            assert addr==(31*f+3*i)%(128) and cmd[i]>>16==3
            assert cmd[i]==hx(row[f'cmd{i}']) and got[i]==ref[addr]==hx(row[f'lo{i}'])==hx(row[f'hi{i}'])
            coverage[i].add(addr)
    assert f==127 and next(stream,None) is None and first==last==set(range(4))
    addrs=[len(v) for v in coverage]
    assert addrs==[128]*4
    return dict(name=name,group_frames=128,valid_bytes=512,valid_per_lane=[128]*4,
        single_lane_edges=16384,samples=32768,distinct_addresses=addrs,first_lanes=sorted(first),
        last_lanes=sorted(last),joint_clock_high=clocks,post_final_bit_settling_samples=tails,post_final_bit_transitions_during_other_clocks=changes,overlap_frames=overlap,lane_OE_edges=bits,flags=pages[1])


def main():
    for name,sig in meta['rtl'].items():
        assert hashlib.sha256((ROOT/'src'/name).read_bytes()).hexdigest()==sig
    assert len(meta['rtl'])==11 and meta['clock_hz']==50000000
    for source in [HERE/'board.v',HERE.parent/'performance/board.xdc']:
        assert hashlib.sha256(source.read_bytes()).hexdigest()==meta['fixture'][source.name]
    for key in ['d1','c1','s1']:
        report=stagger(key) if key=='s1' else run(key)
        assert report==meta['records'][key]['expected']
        print('PASS',key,report['samples'],'GPIO observations,',report['valid_bytes'],
              'valid bytes, distinct addresses',report['distinct_addresses'])


if __name__=='__main__':
    main()
