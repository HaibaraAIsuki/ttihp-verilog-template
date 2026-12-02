"""One CRC-sealed SRAM image, seven programs and independent pin peers."""
import argparse
from pathlib import Path
import random
import json
from tools.host import CheckedHost, DONE, FAULT, RUNNING, image_crc, read_hex
from tools.resident import link
from tools.programs import uart_rx_source,spi_source,i2c_source
from tools.jtag_timing import margin_scan_source
from tools.i2c_recovery import bus_clear_source
from tools.onewire import read_rom_source,validate_ds18b20
from tools.jtag_idcode import idcode_source
from verification.top_sim import Top
from verification.jtag_idcode import IdTarget
from verification.protocols import TAP
from verification.i2c_peer import Bus
from verification.onewire_peer import Device,ref_crc


from tools.showcase import sources


class Passive:
    events=()
    def inspect(self,t):
        assert not t.state>>8
        t.pins(255)


class Uart:
    def __init__(self):self.events=[];self.line=1
    def send(self,t,payload,stop=True):
        rng=random.Random(0x1259)
        when=t.time+11
        for bit in [0]+[(payload>>i)&1 for i in range(8)]+[int(stop),1]:
            self.events.append((when,bit))
            when+=rng.randint(425,443)
    def inspect(self,t):
        while self.events and self.events[0][0]<=t.time:
            when,self.line=self.events.pop(0);assert when==t.time
        t.pins(253|self.line<<1)
        assert not (t.state>>8)


class Spi:
    def __init__(self,reply):
        self.events=[];self.reply=reply;self.bits=[];self.edges=[];self.selects=[]
        self.sck=self.cs=self.miso=1
    def inspect(self,t):
        out=t.state&255;oe=t.state>>8
        assert not oe&~0xb
        ck=out&1 if oe&1 else 1
        cs=out>>3&1 if oe&8 else 1
        if cs!=self.cs:self.selects.append((t.time,cs))
        if not cs and ck!=self.sck:
            self.edges.append(t.time)
            if ck: self.bits.append(out>>1&1)
            else:
                assert len(self.bits)<8
                self.events.append((t.time+22,self.reply>>(7-len(self.bits))&1))
        self.sck,self.cs=ck,cs
        while self.events and self.events[0][0]<=t.time:
            when,self.miso=self.events.pop(0);assert when==t.time
        t.pins(251|self.miso<<2)
    def check(self,payload):
        assert [x[1] for x in self.selects]==[0,1]
        assert len(self.edges)==16 and all(b-a==25 for a,b in zip(self.edges,self.edges[1:]))
        assert len(self.bits)==8 and self.bits==[payload>>i&1 for i in reversed(range(8))]


class I2C:
    def __init__(self,reply,clamp=False):
        self.bus=Bus(0x52,reply);self.events=[];self.scl_low=self.slave_low=False
        self.clamp=clamp;self.sda_clamped=False;self.pulses=0
    def inspect(self,t):
        oe=t.state>>8;out=t.state&255
        assert not (oe&out) and not oe&~3
        low=bool(oe&1)
        if low and not self.scl_low:
            self.pulses+=1
            if self.pulses==12:self.slave_low=True
        if self.scl_low and not low:
            if self.slave_low and self.pulses==12:self.events.append((t.time+487,'release'))
            if self.clamp and len(self.bus.bytes)==4 and oe&2:self.sda_clamped=True
        self.scl_low=low
        while self.events and self.events[0][0]<=t.time:
            when,_=self.events.pop(0);assert when==t.time;self.slave_low=False
        def pins():return 252|(int(not self.slave_low))|(int(self.bus.target_sda and not self.sda_clamped)<<1)
        before=((out|~oe)&pins())&3
        self.bus.observe(t.time,before&1,before>>1)
        after=((out|~oe)&pins())&3
        if before!=after:self.bus.observe(t.time,after&1,after>>1)
        t.pins(pins())
    def check(self,payload,reply):
        assert self.bus.bytes==[(0xa4,True,True),(payload,True,True),(0xa5,True,True),(reply,False,False)]
        assert len(self.bus.starts)==2
        if not self.clamp:assert len(self.bus.stops)==1;self.bus.timing(400)
        else:assert self.sda_clamped and not self.bus.stops


class Recover:
    def __init__(self,at=9):
        self.at=at;self.events=[];self.sda_low=True;self.last_scl=True
        self.count=0;self.stop_rise=None;self.stop=None;self.last_md=False
    def inspect(self,t):
        oe=t.state>>8;out=t.state&255
        assert not (oe&out) and not oe&~3
        scl=not oe&1;md=bool(oe&2)
        if md and not self.last_md:assert not scl and self.count==self.at
        if scl and not self.last_scl:
            if md:self.stop_rise=t.time
            else:
                self.count+=1
                if self.count==self.at:self.events.append((t.time+11,'release'))
        if not md and self.last_md:
            assert self.stop_rise is not None and t.time-self.stop_rise>=30 and not self.sda_low
            self.stop=t.time
        while self.events and self.events[0][0]<=t.time:
            when,_=self.events.pop(0);assert when==t.time;self.sda_low=False
        self.last_scl,self.last_md=scl,md;t.pins(253|(int(not self.sda_low)<<1))


class Jtag:
    def __init__(self,reply):
        self.events=[];self.tap='pause_dr';self.ck=0;self.tdo=1;self.reply=reply
        self.ir=0;self.dr=0;self.ir_updates=[];self.dr_updates=[];self.bits=[];self.edges=[]
    def inspect(self,t):
        out=t.state&255;oe=t.state>>8;ck=out&oe&1
        assert oe in (0,7)
        if ck!=self.ck:
            self.edges.append(t.time)
            if ck:
                if self.tap=='capture_ir':self.ir=1
                elif self.tap=='capture_dr':self.dr=self.reply
                elif self.tap=='shift_ir':self.ir=(self.ir>>1)|((out>>2&1)<<3)
                elif self.tap=='shift_dr':
                    self.bits.append(self.dr&1)
                    self.dr=(self.dr>>1)|((out>>2&1)<<7)
                    self.tdo=1-self.tdo  # Valid hold can end immediately at the sample edge.
                self.tap=TAP[self.tap][out>>1&1]
                if self.tap=='reset':
                    self.ir_updates.clear();self.dr_updates.clear();self.bits.clear()
            elif self.tap=='update_ir':self.ir_updates.append(self.ir)
            elif self.tap=='update_dr':self.dr_updates.append(self.dr)
            elif self.tap=='shift_dr':
                self.events.append((t.time+23,self.dr&1))
            self.ck=ck
        while self.events and self.events[0][0]<=t.time:
            when,self.tdo=self.events.pop(0);assert when==t.time
        t.pins(247|(self.tdo<<3))
    def check(self,payload):
        assert self.tap=='idle' and self.ir_updates==[2] and self.dr_updates==[payload] and len(self.bits)==8
        assert all(b-a>=25 for a,b in zip(self.edges,self.edges[1:]))


def fifo_result(h,n,budget=100000):
    values=[]
    for _ in range(budget):
        s=h.status();assert s in (RUNNING,DONE)
        item=h.pop()
        if item is not None:values.append(item)
        elif s==DONE:
            assert len(values)==n
            return bytes(values)
    raise AssertionError('host FIFO deadline')


def run(library,trace):
    t=Top(library,Passive(),half=5,trace=trace,host_type=CheckedHost);h=t.host
    independent,seg=link(sources())
    package=Path(__file__).resolve().parents[1]/'programs/showcase'
    words=read_hex(package/'showcase.hex')
    manifest=json.loads((package/'windows.json').read_text())
    assert words==independent and manifest['crc16_ccitt_false']==f'{image_crc(words):04X}'
    assert manifest['loaded_words']==len(words)
    assert all(manifest['windows'][k][side]==v[side] for k,v in seg.items() for side in ('first','last'))
    try:
        h.load(words);print('LOAD',len(words),'words crc',hex(image_crc(words)),seg)
        def select(name,peer,od=0,flt=0):
            assert t.state>>8==0,'old program still owns the pins'
            t.peer=peer;peer.inspect(t)
            a=seg[name];h.select(a['first'],a['last'],od,flt)
            assert not t.state>>8 and h.page(2)&128,'selection lost the seal'
            return peer
        # A good frame then bad stop, followed by immediate forced PARK, without reupload.
        for good in True,False:
            p=select('uart',Uart());h.start();p.send(t,0x49,stop=good)
            if good:assert h.finish(5000)==0x49
            else:
                t.advance(5200);assert h.status()==FAULT;h.park()
        p=select('spi',Spi(0x96));h.start(0xa1);assert h.finish(1000)==0x96;p.check(0xa1)
        for clamp in False,True:
            p=select('i2c',I2C(0xb6,clamp),3,3);h.start(0x27)
            if not clamp:assert h.finish(5000)==0xb6
            else:
                t.advance(9000);assert h.status()==FAULT;h.park()
            p.check(0x27,0xb6)
        # The target remains stuck across PARK and releases on the ninth recovery clock.
        p=select('clear',Recover(9),3,3);h.start();assert h.finish(3000)==0
        assert p.count==9 and p.stop and t.time-p.stop>=65
        p=select('jtag',Jtag(0x29));h.start(0x96);assert h.finish(2000)==0x29;p.check(0x96)
        prefix=bytes.fromhex('281b7d96a55499');rom=prefix+bytes([ref_crc(prefix)])
        p=select('onewire',Device(rom,random.Random(0x18b20)),1);h.start()
        assert validate_ds18b20(fifo_result(h,8))==rom and p.command==0x33 and p.edge==73
        p=select('idcode',IdTarget(0x41234093,'pause_ir',lag=16));h.start()
        assert int.from_bytes(fifo_result(h,4),'little')==0x41234093;p.check()
        assert h.page(2)==130 and t.state>>8==0
        print('PASS seven resident programs without an SRAM reload',t.time,'engine clocks',
              'UART good/bad, SPI, I2C stretched and clamped/recovered, JTAG scan/IDCODE, ROM',rom.hex())
        return t.time
    finally:t.close()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--library',type=Path,default=Path('runs/verification/suite/v4d/top/top.so'))
    p.add_argument('--trace',type=Path)
    a=p.parse_args()
    if a.trace:a.trace.parent.mkdir(parents=True,exist_ok=True)
    run(a.library,a.trace)


if __name__=='__main__':main()
