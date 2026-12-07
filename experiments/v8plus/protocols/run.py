"""Compile small RV32I conformance clients and drive a Verilated C+ by public pins only."""
from pathlib import Path
import binascii, ctypes, hashlib, json, random, subprocess as sp, sys
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SDK = ROOT/'experiments/v8/sdk'
OUT = ROOT/'runs/v8plus/protocols/cplus'
sys.path.insert(0,str(ROOT))
from tools import assembler
from verification.i2c_block import RegisterTarget
from verification.jtag_idcode import IdTarget
from verification.onewire_peer import Device as ROM, ref_crc
from experiments.v7_peripherals import firmware as peripheral
from experiments.v7_peripherals.checks import mdio_decode, ws_decode
from experiments.v7_peripherals.test_top import Device
from experiments.v7_management import management
from experiments.v7_management.reference import response
from experiments.v7_mctp import mctp
from experiments.v7_mctp.check import decode


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def step(source, arg=0, drain=0, push=b'', pop=b'', result=256, rounds=1, fault=False, pec=False, badpec=False):
    if isinstance(source,str):
        if '\n' not in source: source=(ROOT/'programs'/f'{source}.ppe').read_text()
        source=assembler.assemble(source,encoder=assembler.encode_v6,limit=256)
    def array(vals):
        return '{'+','.join(map(str,vals))+'}'
    crc=binascii.crc_hqx(b''.join(i.to_bytes(2,'big') for i in source),65535)
    fields=[arg,drain,len(push),len(pop),result,rounds,int(fault),int(pec),int(badpec)]
    return source, '{words%d,'+str(len(source))+','+str(crc)+'},'+','.join(map(str,fields))+','+array(push)+','+array(pop)


def firmware(d,steps):
    header='struct Step {Image image; unsigned arg,drain,push,pop,expected,rounds,fault,pec,badpec; u8 tx[2],rx[8];};\n'
    init=[]
    for i,(words,text) in enumerate(steps):
        header+='static constexpr u16 words%d[]={'%i+','.join(map(str,words))+'};\n'
        init.append('{'+text%i+'}')
    (d/'case.hpp').write_text(header+'static constexpr Step steps[]={'+','.join(init)+'};\n')
    sp.run(['riscv64-unknown-elf-g++','-march=rv32i','-mabi=ilp32','-Os','-ffreestanding','-nostdlib',
            '-fno-exceptions','-fno-rtti','-fno-threadsafe-statics','-msmall-data-limit=0','-fno-use-cxa-atexit',
            '-Wall','-Wextra','-Werror','-DHARTS=1','-DLANES=4','-I',SDK,'-I',d,'-T',SDK/'rv.ld',
            SDK/'crt.S',HERE/'demo.cpp','-o',d/'firmware.elf'],check=True,cwd=d)
    sp.run(['riscv64-unknown-elf-objcopy','-O','binary',d/'firmware.elf',d/'firmware.bin'],check=True)
    data=(d/'firmware.bin').read_bytes()
    assert len(data)<=3584
    boot=data.ljust(4096,b'\xa5')
    (d/'boot.bin').write_bytes(boot)
    return boot


def expand(x):
    return (x&1)|((x&2)<<1)|((x&4)<<2)|((x&8)<<3)


def compact(x):
    return (x&1)|((x>>1)&2)|((x>>2)&4)|((x>>3)&8)


class Pins:
    def __init__(self):
        self.signal=255
        self.time=0
        self.state=0

    def pins(self,external):
        oe=self.state>>8
        self.signal=0xaa|expand((external&~oe)|(self.state&255))


class Uart:
    def __init__(self):
        self.start=None
        self.words=[]

    def inspect(self,t):
        oe=t.state>>8
        assert oe in (0,1)
        if oe:
            if self.start is None:self.start=t.time
            dt=t.time-self.start
            bits=[1,1]+[]
            if dt<2: val=bits[dt]
            else:
                k=(dt-2)//434
                assert k<=9
                val=0 if not k else 1 if k==9 else (len(self.words)>>(k-1))&1
            assert (t.state&1)==val,(t.time,dt,len(self.words))
        elif self.start is not None:
            assert t.time-self.start==4342
            self.words.append(len(self.words))
            self.start=None
        t.pins(255)


class Spi:
    def __init__(self,corrupt=False):
        self.words=[]
        self.bits=[]
        self.clk=0
        self.corrupt=corrupt

    def inspect(self,t):
        oe=t.state>>8
        assert not oe&4
        cs=(t.state|~oe)&8
        clk=t.state&1
        if not cs:
            assert oe==11
            if clk and not self.clk:
                if self.bits:assert t.time-self.edge==50
                self.edge=t.time
                self.bits.append((t.state>>1)&1)
                assert len(self.bits)<=8
            val=0xa5^len(self.words)^int(self.corrupt and not self.words)
            if not clk: t.pins(0xfb|(((val>>(7-min(len(self.bits),7)))&1)<<2))
        elif self.bits:
            assert len(self.bits)==8
            got=sum(x<<(7-k) for k,x in enumerate(self.bits))
            assert got==len(self.words)
            self.words.append(got)
            self.bits=[]
        self.clk=clk


def run(name,steps,peer,check,expect_bad=False):
    d=OUT/name
    d.mkdir(exist_ok=True)
    boot=firmware(d,steps)
    wire=b''.join(boot[i:i+4][::-1] for i in range(0,4096,4))
    trailer=binascii.crc_hqx(wire,65535).to_bytes(2,'big')
    for rst in (0,0,1,1,1,1): assert not tick(rst,0,255)&0xff00
    for i,b in enumerate(wire+trailer):
        tag=128 if i<4096 else 144
        for nib in [b>>4,b&15]:
            status=tick(1,tag|nib,255)
            assert not status&0xa0ff00
    assert status>>16==0x51,hex(status)
    assert tick(1,64,255)>>16==0xc0
    t=Pins()
    flags=[]
    prev=None
    transitions=[]
    for n in range(1,3_000_001):
        raw=tick(1,0,t.signal)
        status=raw>>16
        assert not raw&0xaa00 and status&0xd0==0xc0,(name,n,hex(raw))
        if raw!=prev:transitions.append([n,raw]);prev=raw
        t.state=compact(raw)|(compact(raw>>8)<<8)
        t.time=n
        peer.inspect(t)
        if status&8 and (not flags or flags[-1]!=n-1):flags.append(n)
        if status&0x21:break
    else:raise AssertionError((name,'run deadline'))
    assert status==(0xe0 if expect_bad else 0xc1) and t.state==0,(name,n,hex(raw),flags[:3])
    detail=check(peer)
    assert detail is not False,(name,'peer rejection')
    (d/'transitions.json').write_text(json.dumps(transitions)+'\n')
    info=dict(clocks=n,firmware_bytes=(d/'firmware.bin').stat().st_size,
              image_words=[len(x[0]) for x in steps],boot_sha256=sha(d/'boot.bin'),
              transitions_sha256=sha(d/'transitions.json'),final_status=hex(status),observation=detail)
    (d/'result.json').write_text(json.dumps(info,indent=2)+'\n')
    print(name,n,detail,flush=True)
    return info


def serial_check(p):
    assert p.words==list(range(256))
    return len(p.words)


def check_bus(peer,wire,stops,starts):
    assert peer.bytes==wire and len(peer.stops)==stops and len(peer.starts)==starts,(peer.bytes,wire,peer.starts,peer.stops)
    return dict(bytes=peer.bytes,starts=starts,stops=stops)


def cases():
    yield 'uart',[step('uart_tx',rounds=256)],Uart(),serial_check
    spi=step('spi',result=0xa5,rounds=256)
    yield 'spi',[spi],Spi(),serial_check
    yield 'spi_corrupt',[spi],Spi(True),lambda p:p.words==[0],True
    mem=bytearray(256)
    mem[0x39]=0x9c
    read=step('i2c_read',arg=0x39,drain=3,result=0x9c)
    hdr=[(0xa4,True),(0x39,True),(0xa5,True),(0x9c,False)]
    yield 'i2c_stretch',[read],RegisterTarget(mem,0x52,stretch=11,ticks=420),lambda p:check_bus(p,hdr,1,2)
    fail=step('i2c_read',arg=0x39,drain=3,fault=True)
    yield 'i2c_retry',[fail,read],RegisterTarget(mem,0x52,nack=0),lambda p:check_bus(p,[(0xa4,False)]+hdr,2,3)
    tap=IdTarget(0x41234093,'pause_ir',lag=9)
    yield 'jtag',[step('jtag_idcode',pop=bytes.fromhex('93402341'))],tap,lambda p:(p.check() or p.bits)
    pre=bytes.fromhex('28aa5533cc0180')
    rom=pre+bytes([ref_crc(pre)])
    yield 'onewire',[step('onewire_read_rom',drain=1,pop=rom)],ROM(rom,random.Random(0x18b20)),lambda p:p.edge==73 and p.command==0x33 and rom.hex()
    yield 'ws2812b',[step(peripheral.ws_source(),arg=0x55,push=b'\xaa\x81')],Device('ws',0,0,0x55aa81,None),lambda p:ws_decode(p.rows,b'\x55\xaa\x81',True)
    yield 'mdio',[step(peripheral.mdio_source(1,2,True),drain=2,pop=b'\xaa\x55')],Device('read',1,2,0xaa55,None),lambda p:mdio_decode(p.rows,1,2,True,0xaa55)
    m=bytearray(256)
    m[0x20:0x22]=response(0x40,0x20,1,0x17,'ok')
    m[0x8b:0x8e]=response(0x40,0x8b,2,0x260,'ok')
    def sm(cmd,w,bad=False):
        return step(management.source(w),arg=cmd,drain=3,pop=m[cmd:cmd+w],pec=True,badpec=bad)
    def wire(cmd,w):
        return [(128,True),(cmd,True),(129,True)]+[(m[cmd+i],i<w) for i in range(w+1)]
    yield 'smbus',[sm(0x20,1)],RegisterTarget(m,0x40),lambda p:check_bus(p,wire(0x20,1),1,2)
    yield 'pmbus',[sm(0x20,1),sm(0x8b,2)],RegisterTarget(m,0x40),lambda p:check_bus(p,wire(0x20,1)+wire(0x8b,2),2,4)
    m[0x21]^=128
    yield 'smbus_badpec',[sm(0x20,1,True)],RegisterTarget(m,0x40),lambda p:check_bus(p,wire(0x20,1),1,2)
    def packet(p):
        assert decode(bytes(b for b,ok in p.bytes))==(0x30,0x20,9,8,0,0)
        return check_bus(p,[(v,True) for v in mctp.request()],1,1)
    yield 'mctp',[step(mctp.source(mctp.request()),drain=3)],RegisterTarget(bytes(256),0x30),packet


if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    sp.run(['sha256sum','-c',OUT/'rtl.sha256'],cwd=ROOT,check=True)
    tick=ctypes.CDLL(str(OUT/'cplus.so')).tick
    tick.argtypes=[ctypes.c_uint]*3
    tick.restype=ctypes.c_uint
    ledger={}
    for case in cases():
        if len(sys.argv)>1 and case[0] not in sys.argv[1:]:continue
        ledger[case[0]]=run(*case)
    if len(sys.argv)==1:
        evidence=[HERE/'run.py',HERE/'build.sh',HERE/'demo.cpp',HERE/'bridge.cpp',SDK/'ppe.hpp',SDK/'crt.S',SDK/'rv.ld',OUT/'rtl.sha256',OUT/'cplus.so']
        summary={'inputs':{str(p.relative_to(ROOT)):sha(p) for p in evidence},'cases':ledger}
        (OUT/'results.json').write_text(json.dumps(summary,indent=2)+'\n')
