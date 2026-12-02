# SPDX-License-Identifier: Apache-2.0
"""Observe the actual SPI burst firmware cycle by cycle with a distinct peripheral.

The early peer samples MOSI on designated edges. Data on MISO becomes valid
at a specified number of complete engine periods after each opposite edge.
The preceding bit remains valid until its replacement has been scheduled.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import random
from tools.assembler import assemble
from tools.spi_burst import byte_source, jedec_source
from verification.engine_sim import Engine


def transfer(d, words, mode, half, tx, replies, lags, is_nor=False, filter_miso=False):
    ipol,phase=mode>>1,mode&1
    d.load(words)
    if filter_miso: d.cmd(3,0x40)
    d.pins(255);d.step(8);d.start(tx)
    pcs,pclk=1,ipol
    produced=0;received=[];edge_times=[];select_times=[];mis=1;pending=None
    asserted=False;last_rise=None;last_mosi=None;last_mosi_at=None
    mos_setup=[];end=d.time+8000
    wire=[]
    for byte in replies:
        wire.extend((byte>>k)&1 for k in range(7,-1,-1))
    def launch(now):
        nonlocal pending,produced
        if produced<len(wire):
            assert pending is None  # test peers launch within one clock period
            pending=(now+lags[produced],wire[produced]);produced+=1
    while d.time<end:
        t=d.time;s=d.state;oe=(s>>8)&15;out=s&15
        cs=(out>>3)&1 if oe&8 else 1
        ck=out&1 if oe&1 else ipol
        mosi=(out>>1)&1 if oe&2 else None
        if mosi!=last_mosi: last_mosi,last_mosi_at=mosi,t
        if cs!=pcs:
            select_times.append(t)
            assert ck==ipol
            if not cs:
                assert not asserted
                asserted=True
                if not phase: launch(t)
            else: asserted=False
        if not cs and ck!=pclk:
            edge_times.append(t)
            leading=ck!=ipol
            if leading!=bool(phase):
                assert mosi is not None
                received.append(mosi)
                mos_setup.append(t-last_mosi_at)
            else: launch(t)
        if pending is not None and t>=pending[0]:
            mis=pending[1];pending=None
        d.pins(251|(mis<<2))
        pcs,pclk=cs,ck
        if s>>24!=1: break
        d.step()
    assert s>>24==2 and not(s&0xff00),(mode,half,hex(s))
    assert len(select_times)==2 and len(edge_times)==16*len(replies)
    assert len(mos_setup)==8*len(replies) and min(mos_setup)>=1
    for start in range(0,len(edge_times),16):
        chunk=edge_times[start:start+16]
        assert all(b-a==half for a,b in zip(chunk,chunk[1:])),(half,chunk)
    payload=bytes(sum(bit<<(7-i) for i,bit in enumerate(received[o:o+8])) for o in range(0,len(received),8))
    assert payload==(b'\x9f\0\0\0' if is_nor else bytes([tx])),(mode,half,tx,payload)
    if is_nor:
        outbytes=[]
        for _ in range(2):
            assert d.fifo&1
            outbytes.append(d.fifo>>8)
            d.cmd(9)
        assert not d.fifo&1
        result=bytes(outbytes+[(s>>16)&255])
    else: result=bytes([(s>>16)&255])
    return (result==bytes(replies[-len(result):]), (select_times[-1]-select_times[0]),
            min(mos_setup))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--library',type=Path,required=True)
    p.add_argument('--rounds',type=int,default=12)
    p.add_argument('--seed',type=int,default=15999);p.add_argument('--out',type=Path,required=True)
    a=p.parse_args();rng=random.Random(a.seed);d=Engine(a.library);summary={}
    try:
        for h in (2,3,4,5,10,25):
            for filt in (0,1):
                for mode in range(4):
                    words=assemble(byte_source(mode,h))
                    row={'words':len(words),'limit':None,'points':[]}
                    # Positive and deliberate out-of-budget controls. Using toggling
                    # alternating data guarantees the late peer cannot hide in idle.
                    for lag in sorted(set([0,1,2,3,h-2,h-1,h, max(0,h-5),max(0,h-4)])):
                        if lag>=2*h:continue
                        c=Counter()
                        for x,y in [(0x55,0xaa),(0xaa,0x55),(0,255),(255,0)]+[
                                (rng.randrange(256),rng.randrange(256)) for _ in range(a.rounds)]:
                            good,dwell,setup=transfer(d,words,mode,h,x,[y],[lag]*8,filter_miso=bool(filt))
                            c['matched' if good else 'mismatch']+=1
                        row['points'].append({'lag':lag,**c,'cs_active_ticks':dwell,'mosi_setup_min_in_last':setup})
                        if c['mismatch']==0: row['limit']=lag
                    required=h-2-3*filt
                    # Peer changes just after the initiating engine edge. A raw
                    # value on the edge itself can take one fewer sync clock.
                    if required>=0:
                        assert all(x.get('mismatch',0)==0 for x in row['points'] if x['lag']<=required), (h,mode,filt,row)
                    if filt==0:
                        assert any(x.get('mismatch',0)>0 for x in row['points'] if x['lag']>=h-1),row
                    summary[f'h{h}/filter{filt}/mode{mode}']=row
            wrds=assemble(jedec_source(h));c=Counter()
            for l in range(a.rounds*4):
                reply=[0xff]+[rng.randrange(256) for _ in range(3)]
                lag=[rng.randrange(max(1,h-1)) for _ in range(32)]
                good,dwell,setup=transfer(d,wrds,0,h,0,reply,lag,is_nor=True)
                assert good,(h,reply,lag)
                c['ok']+=1
            summary[f'h{h}/nor-read-id']={'image_words':len(wrds),'matched':c['ok'],'cs_active_ticks':dwell}
        a.out.write_text(json.dumps({'scope':'real compiled V4d RTL, independent digital SPI peripheral; no package electrical measurements',
                                     'seed':a.seed,'rounds':a.rounds,'runs':summary},indent=2)+'\n')
        print('PASS',len(summary),'SPI observation groups')
        for k,v in summary.items():
            if 'mode0' in k or 'nor-read-id' in k:
                print(k,v.get('limit',v))
    finally:d.close()


if __name__=='__main__':main()
