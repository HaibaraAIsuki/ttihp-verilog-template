#!/usr/bin/env python3
"""Connect the shipped C99 host callbacks to the real chip bus over USB JTAG."""
import argparse
from contextlib import closing
import ctypes as C
import hashlib
import json
from pathlib import Path
import random
import sys
import time

from link import Board,LabLink,ROOT
sys.path.insert(0,str(ROOT))
import async_link
from peers import uart_check,spi_check,i2c_decode,i2c_timing,jtag_check
from tools import programs as fw
from tools.resident import link
from verification.c_driver import Host,OUT,IN,WAIT,setup_api,OK,FAULT,TIMEOUT,EMPTY,FULL
from park import park


class Wire:
    def __init__(self,board):
        self.b=board;self.level=1;self.pending=[];self.transfers=0;self.half_periods=0
        self.log=hashlib.sha256();self.exc=None
        self.callbacks=(OUT(self.write),IN(self.read),WAIT(self.wait))
    def write(self,_,v):self.level=v
    def wait(self,_):
        try:
            self.half_periods+=1;self.pending.append(0x80|self.level)
            if len(self.pending)>=4000 and self.level&1:self.flush()
        except Exception as e:self.exc=e
    def read(self,_):
        try:return self.flush()
        except Exception as e:self.exc=e;return 255
    def flush(self):
        if self.exc:raise self.exc
        # USB capture/exit returns the test host to CS-high. Split large
        # uploads only while CS is high. Six identical symbols settle UO.
        assert self.level&1
        wave=[0]*4+self.pending+[0x80|self.level]*6
        clean=async_link.send(self.b.link,wave,1)
        self.log.update(bytes(wave)); self.log.update(clean)
        self.transfers+=1;self.pending=[]
        return clean[len(wave)-1]


def suite(b,lib,rounds,seed,emit):
    rng=random.Random(seed);wire=Wire(b);host=Host();h=C.byref(host);v=C.c_uint8();p=C.byref(v)
    def check(fn,rc,*args):
        got=getattr(lib,'ppe1_'+fn)(h,*args)
        if wire.exc:raise wire.exc
        assert got==rc,(fn,rc,got)
    b.words([0xa2000001])
    check('init',OK,None,*wire.callbacks)
    for n in range(rounds):
        mode=n%4;addr=8+rng.randrange(112); ans=rng.randrange(256);tx=rng.randrange(256)
        ir=rng.randrange(16);initial=rng.randrange(16)
        items=[('uart',fw.uart_tx_source()),('spi',fw.spi_source(mode)),('i2c',fw.i2c_source(True,addr,400)),
               ('jtag',fw.jtag_source(8,ir,4)),('error','FAIL'),('repeat','CHECKPOINT\nJUMP 0'),
               ('pipe','TXGET FOREVER\n'+('TXBIT 0, LSB\nDELAY 5\nSAMPLE 0, LSB\n'*8)+'DRIVE 1,0,0\nRXPUT FOREVER\nFAIL')]
        rng.shuffle(items)
        # A local JMP is relocated by the linker when this segment moves.
        items=[(k,('again:\nCHECKPOINT\nJUMP again' if k=='repeat' else val)) for k,val in items]
        image,segments=link(items); img=(C.c_uint16*len(image))(*image)
        check('load',OK,img,len(image)); assert host.length==len(image)
        for name in [t[0] for t in items if t[0] in ('spi','i2c','jtag','uart')]:
            q=segments[name];od=3 if name=='i2c' else 0
            check('select',OK,q['first'],q['last'],od,0)
            b.words([0xa2000000])
            init=(0,0,15);cfg=expected=0
            if name=='spi':init=(0,0,8|mode>>1);cfg=2|mode<<4|ans<<8;expected=ans
            if name=='i2c':cfg=3|ans<<8|addr<<16;expected=tx^ans
            if name=='jtag':init=(0,0,0);cfg=1|initial<<4|ans<<8;expected=ans
            b.peer([],init);b.words([0xa0000000|cfg,0xa2000001,0xc0000000])
            check('start',OK,tx);check('finish',OK,100,p);assert v.value==expected,(name,v.value,expected)
            b.words([0xa2000000]);s,r,f,rows=b.finish();assert (s,r)==(0xa2,expected)
            if name=='uart':uart_check(rows,tx,434)
            elif name=='spi':spi_check(rows,mode,tx,ans)
            elif name=='jtag':jtag_check(rows,tx,ans,ir,8,4,initial)
            else:
                assert i2c_decode(rows)==['S',(addr<<1,0),(tx,0),'Sr',(addr<<1|1,0),(expected,1),'P']
                i2c_timing(rows,400)
            emit(dict(round=n,name=name,mode=mode,tx=tx,result=r,source_words=len(image),
                      window=q,status=s,queue_pages=b.page(7),physical_edges=[[z.t,z.raw] for z in rows]))
            b.words([0xa0000000,0xa2000001])
        # A byte enqueued before the sticky failure can be drained by C.
        q=segments['pipe'];check('select',OK,q['first'],q['last'],0,0)
        check('pop',EMPTY,p);check('push',OK,tx);check('push',OK,ans);check('push',FULL,17)
        start_rc=lib.ppe1_start(h,0);assert start_rc in (OK,FAULT),(start_rc,'rapid fault');check('finish',FAULT,50,p);check('pop',OK,p);assert v.value==tx
        check('pop',FAULT,p);check('park',OK)
        emit(dict(round=n,name='fifo_fault_drain',first=tx,second=ans,popped=v.value))
        q=segments['repeat'];check('select',OK,q['first'],q['last'],0,0)
        check('start',OK,0);check('request_stop',OK);check('finish',OK,50,p)
        check('start',OK,0);check('finish',TIMEOUT,2,p)
        emit(dict(round=n,name='cooperative_stop_and_timeout'))
        # Real deselection invalidates the retained software length.
        b.words([0x70000000,0x70000001]);check('start',FAULT,0);assert host.length==0
        emit(dict(round=n,name='reselection_rejects_stale_image'))
    b.words([0xa2000000])
    return dict(actual_usb_scans=wire.transfers,c_host_half_periods=wire.half_periods,
                usb_symbol_and_return_digest=wire.log.hexdigest())


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--library',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    p.add_argument('--bit',type=Path,required=True,help='Known resident board bitstream, for provenance only')
    p.add_argument('--rounds',type=int,default=8);p.add_argument('--seed',type=lambda s:int(s,0),default=0xc99)
    a=p.parse_args();a.out.mkdir(exist_ok=False,parents=True);lib=setup_api(a.library)
    meta=dict(seed=a.seed,rounds=a.rounds,started=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),
              sha256={str(f):hashlib.sha256(f.read_bytes()).hexdigest() for f in
                      [a.library,a.bit,ROOT/'tools/c/ppe1.c',ROOT/'tools/c/ppe1.h',Path(__file__)]})
    with closing(LabLink()) as j,(a.out/'cases.ndjson').open('w',buffering=1) as out:
        def emit(row):
            out.write(json.dumps(row,separators=(',',':'))+'\n')
            meta['complete_cases']=meta.get('complete_cases',0)+1
        j.ir(2);b=Board(j)
        try:meta.update(suite(b,lib,a.rounds,a.seed,emit));meta['status']='passed'
        except Exception as e:meta['status']='failed';meta['error']=repr(e);raise
        finally:
            meta['parked']=park(j)
            (a.out/'report.json').write_text(json.dumps(meta,indent=2)+'\n')
            print(json.dumps(meta,indent=2))
if __name__=='__main__':main()
