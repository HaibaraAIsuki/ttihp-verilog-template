#!/usr/bin/env python3
"""Run a reproducible board campaign and retain pin traces from the actual PL."""
import argparse
import hashlib
import json
from datetime import datetime, timezone
import platform
import random
import sys
import time
import traceback
from contextlib import closing
from pathlib import Path

sys.dont_write_bytecode = True
from link import Board, LabLink, ROOT
sys.path.insert(0,str(ROOT))
from tools import programs as fw
from peers import (uart_source, uart_check, spi_source, spi_check, i2c_source,
                   i2c_decode, i2c_timing, jtag_source, jtag_check, pulse_source)


class Campaign:
    def __init__(self, board, out, seed):
        self.b=board
        self.out=out
        self.log=(out/'tests.ndjson').open('w',buffering=1)
        self.seed=seed
        self.rng=random.Random(seed)
        self.passed=self.failed=0
        self.last_status=None

    def case(self,name,img,peer,*,data=0,expected=0,status=0xa2,od=0,init=(0,0,15),
             decode=None,dist=(0,0),peer_abort=False,force=False,target=None,inspect=None):
        b=self.b
        info=dict(index=self.passed+self.failed,name=name,tx=data,expected=expected,
                  expected_status=status,od=od,dist=dist,peer_idle=init,
                  image_words=img,peer_words=peer,target=target)
        try:
            if self.last_status!=0xa2 or b.image!=(tuple(img),od) or force:
                b.load(img,od)
            b.peer(peer,init)
            if target is not None:
                mode,param,answer,address,option=target
                b.words([0xa0000000 | address<<16 | answer<<8 | param<<4 | mode,
                         0xa1000000 | option])
            s,r,flags,rows=b.run(data,dist)
            info.update(status=s,result=r,flags=flags,trace=[[row.t,row.raw] for row in rows])
            assert s==status, ('status',hex(s),hex(status))
            assert expected is None or r==expected,('data',hex(r),expected)
            if not peer_abort:
                assert not flags&((1<<17)|(1<<14)),('peer failed or still waiting', hex(flags),hex(b.page(3)))
            if decode: decode(rows)
            if target is not None:
                pages=[b.page(n) for n in (4,5,6)]
                info['target_readback']=pages
                if inspect: inspect(*pages)
            self.last_status=s
            self.passed+=1
            info['ok']=True
        except Exception as exc:
            self.failed+=1; self.last_status=None
            info.update(ok=False,error=str(exc),stack=traceback.format_exc())
            print('FAIL',name,repr(exc),flush=True)
        if target is not None: b.words([0xa0000000])
        if dist[0]==2: b.words([0x70000001])
        self.log.write(json.dumps(info,separators=(',',':'))+'\n')
        if (self.failed+self.passed)%100==0: print(self.passed,'pass',self.failed,'fail',flush=True)

    def uart(self,num):
        for baud in (115200,9600):
            period=round(50e6/baud)
            values=[0,0xff,0x55,0xaa,1,0x80,0x81,0x7e]+[self.rng.randrange(256) for _ in range(num)]
            for i,v in enumerate(values):
                width=round(period*(1+[-.02,0,.02][i%3]))
                ph=self.rng.randint(16,475)
                self.case(f'uart/rx/{baud}/{width}/{ph}/{v:02x}',fw.uart_rx(baud),
                          uart_source(v,width,ph),init=(2,2,15),expected=v)
                self.case(f'uart/tx/{baud}/{v:02x}',fw.uart_tx(baud),[0],data=v,
                          decode=lambda rows: uart_check(rows,v,period))
            for typ,peer in [('stop',uart_source(0,period,32,0)),('glitch',uart_source(0,period,32,glitch=12)),
                             ('idle',[0])]:
                self.case(f'uart/{typ}/{baud}',fw.uart_rx(baud),peer,init=(2,2,15),
                          status=0xa4,expected=None)

    def spi(self,num):
        for mode in range(4):
            values=[(0,255),(255,0),(0x55,0xaa),(0x80,1),(0x01,0x80),
                    (0xaa,0x55)]+[(self.rng.randrange(256),self.rng.randrange(256)) for _ in range(num)]
            for tx,rx in values:
                self.case(f'spi/{mode}/{tx:02x}/{rx:02x}',fw.spi(mode),spi_source(mode,rx),
                          init=(4,0,(12|(mode>>1))),data=tx,expected=rx,
                          decode=lambda rows:spi_check(rows,mode,tx,rx))

    def i2c(self,num):
        for khz in (100,400):
            for read in (False,True):
                for i in range(4+num):
                    address=[0x08,0x52,0x77,0x3a][i%4]
                    data=[0,0xff,0x55,0xaa][i] if i<4 else self.rng.randrange(256)
                    rx=[0xff,0,0xaa,0x55][i] if i<4 else self.rng.randrange(256)
                    img=(fw.i2c_read if read else fw.i2c_write)(address,khz)
                    stretch=[0,7,250,500][i%4]
                    events=['S',(address<<1,0),(data,0)]
                    if read: events+=['Sr',((address<<1)|1,0),(rx,1)]
                    events+=['P']
                    def decode(rows):
                        i2c_timing(rows,khz)
                        obs=i2c_decode(rows)
                        assert obs==events,(obs,events)
                    self.case(f'i2c/{"r" if read else "w"}/{khz}/{address:02x}/{data:02x}/{rx:02x}/stretch{stretch}',
                              img,i2c_source(read,rx,stretch=stretch,stretch_at=i%2),od=3,data=data,
                              expected=rx if read else 0,decode=decode)
                for idx in range(1,4 if read else 3):
                    self.case(f'i2c/nack/{khz}/{read}/{idx}',img,i2c_source(read,0,nack=idx),
                              od=3,status=0xa4,expected=None)
                self.case(f'i2c/stuck_scl/{khz}/{read}',img,[0],od=3,init=(1,0,15),status=0xa4,expected=None)
                self.case(f'i2c/stuck_sda/{khz}/{read}',img,[0],od=3,init=(2,0,15),status=0xa4,expected=None)
                self.case(f'i2c/stretch_timeout/{khz}/{read}',img,i2c_source(read,stretch=560),od=3,
                          status=0xa4,expected=None,peer_abort=True)

    def jtag(self,num):
        for n in range(1,9):
            for i in range(3+num):
                irbits=(1 if i==0 else 4 if i==1 else 8)
                ir=self.rng.randrange(1<<irbits)
                tx=self.rng.randrange(256); rx=self.rng.randrange(256)
                self.case(f'jtag/{n}/{irbits}/{ir:02x}/{tx:02x}/{rx:02x}',
                          fw.jtag_scan(n,ir,irbits),jtag_source(rx,n,irbits),
                          init=(8,0,0),data=tx,expected=(rx&((1<<n)-1))<<(8-n),
                          decode=lambda rows:jtag_check(rows,tx,rx,ir,n,irbits))

    def targets(self,num):
        from experiments.v2.firmware import i2c_checked
        for n in range(1,9):
            for start in range(16):
                # Use the exact same independent TAP decoder for all 16
                # possible pre-test states, including Shift-IR and Shift-DR.
                tx=self.rng.randrange(256); val=self.rng.randrange(256)
                irbits=1+(n+start)%8
                ir=self.rng.randrange(1<<irbits)
                endval=(val>>n) | ((tx&((1<<n)-1))<<(8-n))
                def inspect(a,b,c):
                    assert (a>>28,a>>24&15,a>>16&255,a&255)==(1,1,16+irbits+n,endval),hex(a)
                    assert c>>24==((1>>irbits)|(ir<<(8-irbits))),hex(c)
                self.case(f'tap/state{start}/ir{irbits}/dr{n}/{val:02x}/{tx:02x}',
                          fw.jtag_scan(n,ir,irbits),[],init=(0,0,0),data=tx,
                          target=(1,start,val,0,0),expected=(val&((1<<n)-1))<<(8-n),
                          decode=lambda rows:jtag_check(rows,tx,val,ir,n,irbits,start),inspect=inspect)
        for mode in range(4):
            for i in range(6+num):
                tx=self.rng.randrange(256); val=self.rng.randrange(256)
                def inspect(a,b,c):
                    assert (a>>28,a>>16&255,a>>8&255,a&255)==(2,8,1,tx),hex(a)
                self.case(f'spi_target/{mode}/{tx:02x}/{val:02x}',fw.spi(mode),[],
                          init=(0,0,8 | mode>>1),data=tx,expected=val,
                          target=(2,mode,val,0,0),decode=lambda rows:spi_check(rows,mode,tx,val),
                          inspect=inspect)
        for khz in (100,400):
            for read in (False,True):
                for i in range(12+num):
                    addr=8+self.rng.randrange(112)
                    data=self.rng.randrange(256); seed=self.rng.randrange(256)
                    val=seed^data; nbyte=2+read
                    # Some targets do not recognize our address. Others
                    # deliberately decline a specified byte using a NACK.
                    wrong=i%6==1
                    nack=0 if wrong else (i%(nbyte+1) if i%6>1 else 0)
                    fail=wrong or bool(nack)
                    target_addr=(addr^1) if wrong else addr
                    img=i2c_checked(read,addr,khz)
                    messages=[(addr<<1,0),(data,0)]
                    if read: messages.extend(['Sr',(addr<<1|1,0),(val,1)])
                    if wrong: events=['S',(addr<<1,1),'P']
                    elif nack==1: events=['S',(addr<<1,1),'P']
                    elif nack==2: events=['S',(addr<<1,0),(data,1),'P']
                    elif nack==3: events=['S',(addr<<1,0),(data,0),'Sr',(addr<<1|1,1),'P']
                    else: events=['S']+messages+['P']
                    def decode(rows):
                        obs=i2c_decode(rows)
                        assert obs==events,(obs,events)
                        i2c_timing(rows,khz)
                    def inspect(a,b,c):
                        assert (b>>24,b>>16&255)==(events.count('S')+events.count('Sr'),1),hex(b)
                        assert (b>>8&255,b&255)==(sum(t[1]==0 for t in events if isinstance(t,tuple)),
                                                    sum(t[1]==1 for t in events if isinstance(t,tuple))),hex(b)
                    self.case(f'i2c_target/{khz}/{"r" if read else "w"}/{addr:02x}/{data:02x}/wrong{int(wrong)}/nack{nack}',
                              img,[],od=3,data=data,target=(3,0,seed,target_addr,nack),
                              status=0xa4 if fail else 0xa2,expected=None if fail else (val if read else 0),
                              decode=decode,inspect=inspect)

    def disturb(self,num):
        models=[
            ('uart_tx',fw.uart_tx(9600),[0],(0,0,15),0),
            ('spi',fw.spi(3),spi_source(3,0xa5),(4,0,13),0),
            ('i2c',fw.i2c_read(0x51,100),i2c_source(True,0x35),(0,0,15),3),
            ('jtag',fw.jtag_scan(),jtag_source(0x91),(8,0,0),0)]
        delays=[[100,5400,38000],[15,120,350],[20,1000,9000],[20,350,800]]
        for idx,(name,img,code,init,od) in enumerate(models):
            for action in (1,2,3):
                for delay in (delays[idx] if action!=3 or name!='spi' else [4,16,40]):
                    end=0xa0 if action in (1,2) else 0xa4
                    def decode(rows):
                        active=[r for r in rows if r.status&1 or r.oe]
                        assert active
                        assert rows[-1].oe==0 and rows[-1].status == (end&7)
                        if action in (1,2):
                            assert all(r.oe==0 for r in rows if r.t>=delay+3), (delay,rows[-8:])
                    self.case(f'disturb/{name}/action{action}/t{delay}',img,code,
                              init=init,od=od,data=0xa5,dist=(action,delay),status=end,
                              expected=None,peer_abort=True,decode=decode,force=True)

    def asynchronous(self,num):
        from extra import async_suite
        async_suite(self,num)

    def fifo(self,num):
        from extra import fifo_suite
        fifo_suite(self,num)

    def uart_service(self,num):
        from uart_service import suite
        suite(self,num)

    def half_old(self,num):
        from short_reset import half_cycles
        half_cycles(self,num,False)

    def half_guarded(self,num):
        from short_reset import half_cycles
        half_cycles(self,num,True)

    def traffic(self,num):
        from traffic import suite
        suite(self,num)

    def short_unguarded(self,num):
        from short_reset import suite
        suite(self,num,False)

    def short_guarded(self,num):
        from short_reset import suite
        suite(self,num,True)

    def all_bytes(self,num):
        from all_bytes import suite
        suite(self,num)

    def uart_envelope(self,num):
        from uart_envelope import suite
        suite(self,num)

    def forward_old(self,num):
        from forward import suite
        suite(self,num,False)

    def forward_new(self,num):
        from forward import suite
        suite(self,num,True)

    def showcase(self,num):
        from showcase_board import suite
        suite(self,num)

    def memory_old(self,num):
        from memory_activity import suite
        suite(self,num,False)

    def memory_new(self,num):
        from memory_activity import suite
        suite(self,num,True)

    def devices(self,num):
        from devices import suite
        suite(self,num)

    def fast_spi(self,num):
        from fast_spi import suite
        suite(self,num)

    def tdo_aperture(self,num):
        from jtag_margin import aperture
        aperture(self,num)

    def jtag_margin(self,num):
        from jtag_margin import suite
        suite(self,num)

    def stop_rise(self,num):
        from stop_release import suite
        suite(self,num)

    def recovery(self,num):
        from recovery import suite
        suite(self,num)

    def margins(self,num):
        from margins import suite
        suite(self,num)

    def release_hold(self,num):
        from pads import suite
        suite(self,num,True)

    def release_reference(self,num):
        from pads import suite
        suite(self,num,False)

    def system(self,num):
        from system_demo import suite
        suite(self,num)

    def spikes(self,num):
        from spikes import suite
        suite(self,num)

    def tap_pause(self,num):
        from tap import suite
        suite(self,num)

    def onewire(self,num):
        from onewire import suite
        suite(self,num)

    def filter(self,num):
        from v4c import filter_suite
        filter_suite(self,num)

    def seal(self,num):
        from v4c import seals
        seals(self,num)

    def seal_exhaustive(self,num):
        from v4c import seals
        seals(self,num,exhaustive=True)

    def hostpins(self,num):
        from host_bus import suite
        suite(self,num)

    def resident(self,num):
        from resident import suite
        suite(self,num)

    def continuous(self,num):
        from stream import uart_suite
        uart_suite(self,num)

    def mixed(self,num):
        from extra import mixed_suite
        mixed_suite(self,num)

    def pulse(self,num):
        for i in range(8+num):
            v=i if num>248 else self.rng.randrange(256)
            self.case(f'pulse/{v:02x}',fw.pulse_rx(),pulse_source(v),init=(1,0,0),expected=v)


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--bit',type=Path)
    p.add_argument('--seed',type=lambda x:int(x,0),default=0x702)
    p.add_argument('--revision',type=int,choices=(3,4),default=3)
    p.add_argument('--random',type=int,default=0)
    p.add_argument('--suites',nargs='+',default=['uart','spi','i2c','jtag','pulse'])
    a=p.parse_args()
    a.out.mkdir(exist_ok=False,parents=True)
    meta={'revision':a.revision,'seed':a.seed,'random':a.random,'suites':a.suites,'python':platform.python_version(),
          'utc':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),'bit':str(a.bit) if a.bit else None}
    if a.bit: meta['bit_sha256']=hashlib.sha256(a.bit.read_bytes()).hexdigest()
    evidence_files=list((ROOT/'fpga').glob('*.py'))+list((ROOT/'tools').glob('*.py'))
    evidence_files+=[ROOT/'experiments/receiver/jtag.py']
    evidence_files+=[p for v in ('v2','v3','forward') if (p:=ROOT/'experiments'/v/'firmware.py').exists()]
    evidence_files+=list((ROOT/'programs/showcase').glob('*'))
    meta['scripts']={str(f.relative_to(ROOT)):hashlib.sha256(f.read_bytes()).hexdigest()
                     for f in sorted(evidence_files) if f.is_file()}
    with closing(LabLink()) as link:
        if a.bit: link.configure(a.bit)
        link.ir(2)
        c=Campaign(Board(link),a.out,a.seed)
        c.rev=a.revision
        try:
            for s in a.suites:
                # Start each independent suite at the documented fixture reset.
                # In-suite handovers intentionally retain the live DUT and queues.
                c.b.words([0x10000000]); c.b.image=None; c.last_status=None
                print('Running',s,flush=True)
                getattr(c,s)(a.random)
        except Exception:
            c.failed+=1
            meta['suite_exception']=traceback.format_exc()
            print(meta['suite_exception'],flush=True)
        finally:
            # End each run with the DUT deselected and all protocol lanes released.
            c.b.words([0x10000000,0x70000000])
            meta.update(passed=c.passed,failed=c.failed,finished_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()))
            (a.out/'summary.json').write_text(json.dumps(meta,indent=2)+'\n')
        print(json.dumps(meta,indent=2),flush=True)
        return int(bool(c.failed))

if __name__=='__main__':
    raise SystemExit(main())
