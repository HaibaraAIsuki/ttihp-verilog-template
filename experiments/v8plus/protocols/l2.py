"""Independent C+ boot, peer and recovery checks for the three primary digital roles."""
from run import (OUT, ROOT, HERE, SDK, Pins, compact, firmware, sha, step, RegisterTarget,
                 ctypes, random, binascii, json, sp)
from tools.programs import i2c_source
from pathlib import Path

SEED=0x70C0A5
rng=random.Random(SEED)
LAB=OUT.parent/'l2'
records={}
tick=ctypes.CDLL(str(OUT/'cplus.so')).tick
tick.argtypes=[ctypes.c_uint]*3
tick.restype=ctypes.c_uint


def prepare(name,steps):
    d=LAB/name
    d.mkdir(exist_ok=True)
    blob=firmware(d,steps)
    wire=b''.join(blob[i:i+4][::-1] for i in range(0,4096,4))
    trailer=binascii.crc_hqx(wire,65535).to_bytes(2,'big')
    controls=[tag|nib for k,b in enumerate(wire+trailer) for tag in [128 if k<4096 else 144] for nib in (b>>4,b&15)]
    records[name]=dict(boot=sha(d/'boot.bin'),image=sha(d/'case.hpp'),words=[len(t[0]) for t in steps],trials=[])
    return name,controls


def drive(profile,peer,expected=0xc1):
    name,controls=profile
    for rst in (0,0,1,1,1,1):
        assert not tick(rst,0,255)&0xff00
    for ui in controls:
        status=tick(1,ui,255)
        assert not status&0xa0ff00
    assert status>>16==0x51 and tick(1,64,255)>>16==0xc0
    t=Pins()
    last=0
    edges=[]
    fault=[]
    for n in range(1,400001):
        raw=tick(1,0,t.signal)
        status=raw>>16
        assert not raw&0xaa00 and status&0xd0==0xc0,(name,n,hex(raw))
        if status&8 and not last&8:fault.append(n)
        if status&4 and not last&4:edges.append(n)
        last=status
        t.state=compact(raw)|(compact(raw>>8)<<8)
        t.time=n
        if peer.apply(t,status,edges):
            assert expected==0 and t.state>>8
            assert tick(0,0,255)==0
            status=0
            break
        if status&0x21:
            assert t.state==0
            break
    else:raise AssertionError((name,'deadline'))
    assert status==expected,(name,n,hex(status),edges,fault,vars(peer))
    assert len(fault)==peer.faults,(name,edges,fault)
    details=peer.verify()
    records[name]['trials'].append(dict(clocks=n,status=hex(status),starts=edges,fault=fault,details=details))


class Rx:
    def __init__(self,seq):
        self.seq=seq
        self.faults=sum(reason!='normal' for _,_,_,reason in seq)
        self.started=0

    def apply(self,t,status,edges):
        assert not t.state>>8
        if self.seq[0][-1]=='break' and not edges:
            t.pins(253)
            return
        v=1
        if edges:
            self.started=len(edges)
            byte,period,delay,reason=self.seq[len(edges)-1]
            dt=t.time-edges[-1]-delay
            if reason=='break' and len(edges)==1 and status&4:v=0
            elif status&4 and 0<=dt<10*period:
                bit=dt//period
                v=0 if bit==0 else int(reason=='normal') if bit==9 else byte>>(bit-1)&1
        t.pins(253|(v<<1))

    def verify(self):
        assert self.started==len(self.seq)
        return self.seq


class Spi:
    faults=0
    def __init__(self,tx,rx,delay,cut=0):
        self.tx=tx
        self.rx=rx
        self.delay=delay
        self.cut=cut
        self.rise=[]
        self.fall=[]
        self.bits=[]
        self.cs=1
        self.sck=0
        self.miso=1
        self.end=None
        self.update=None

    def apply(self,t,status,edges):
        oe=t.state>>8
        assert oe in (0,11,2)
        cs=bool((t.state|~oe)&8)
        clk=t.state&1
        if self.cs and not cs:
            self.begin=t.time
            self.update=t.time+self.delay
        if not cs:
            assert oe==11
            if not clk and self.sck:
                self.fall.append(t.time)
                self.update=t.time+self.delay
            if clk and not self.sck:
                self.rise.append(t.time)
                self.bits.append(t.state>>1&1)
                if self.cut==len(self.bits):return True
            if self.update==t.time and len(self.bits)<8:
                self.miso=self.rx>>(7-len(self.bits))&1
        if cs and not self.cs:
            self.end=t.time
        t.pins(0xfb|(self.miso<<2))
        self.cs=cs
        self.sck=clk

    def verify(self):
        assert self.bits==[self.tx>>i&1 for i in range(7,7-len(self.bits),-1)]
        assert len(self.bits)==(self.cut or 8)
        assert all(y-x==50 for x,y in zip(self.rise,self.rise[1:]))
        if not self.cut:
            assert len(self.fall)==8 and self.end-self.fall[-1]>=25
            assert self.rise[0]-self.begin>=24
        return dict(tx=self.tx,rx=self.rx,delay=self.delay,bits=len(self.bits),
                    select_to_first=self.rise[0]-self.begin,hold=None if self.cut else self.end-self.fall[-1])


class Bus:
    def __init__(self,reg,value,stretch,nack=None,stuck=False):
        memory=bytearray(256)
        memory[reg]=value
        self.p=RegisterTarget(memory,0x52,nack=nack,stretch=11,ticks=stretch)
        self.reg=reg
        self.value=value
        self.stuck=stuck
        self.faults=int(nack is not None or stuck)
        self.freed=False

    def apply(self,t,status,edges):
        if self.stuck and not self.freed:
            assert t.state==0
            t.pins(254)
            if status&8:self.freed=True
        else:self.p.inspect(t)

    def verify(self):
        p=self.p
        hdr=[(164,True),(self.reg,True),(165,True),(self.value,False)]
        prior=[] if p.nack is None else hdr[:p.nack]+[(hdr[p.nack][0],False)]
        assert p.bytes==prior+hdr and len(p.stops)==1+bool(prior)
        assert len(p.starts)==2+(0 if not prior else 1+int(p.nack==2))
        assert self.freed==self.stuck
        rises=[t for t,v in p.edges if v]
        period=min(b-a for a,b in zip(rises,rises[1:]))
        assert period>=500
        return dict(register=self.reg,reply=self.value,stretch=p.ticks,nack=p.nack,stuck=self.stuck,
                    min_period=period,starts=len(p.starts),stops=len(p.stops))


def uart():
    for i in range(18):
        v=[0,255,0x55,0xaa][i] if i<4 else rng.randrange(256)
        period=[425,443,434,434][i] if i<4 else rng.randint(426,442)
        delay=[1,500,10,10][i] if i<4 else rng.randint(1,490)
        drive(prepare(f'uart_{i}',[step('uart_rx',result=v)]),Rx([(v,period,delay,'normal')]))
    for reason in ('break','badstop'):
        v=rng.randrange(256)
        drive(prepare('uart_'+reason,[step('uart_rx',fault=True),step('uart_rx',result=v)]),
              Rx([(0x57,434,12,reason),(v,434,32,'normal')]))


def spi():
    for i in range(18):
        tx,rx,delay=[(0,255,0),(255,0,20),(0x55,0xaa,21),(0xaa,0x55,22)][i] if i<4 else (rng.randrange(256),rng.randrange(256),rng.randrange(22))
        profile=prepare(f'spi_{i}',[step('spi',arg=tx,result=rx)])
        if i<7:drive(profile,Spi(tx,rx,delay,i+1),0)
        if i==0:drive(profile,Spi(tx,rx^1,delay),0xe0)
        drive(profile,Spi(tx,rx,delay))


def i2c():
    image=i2c_source(True,0x52,100)
    for i in range(18):
        reg,val,stretch=[(0,255,0),(255,0,480),(0xa5,0x5a,504),(0x55,0xaa,508)][i] if i<4 else (rng.randrange(256),rng.randrange(256),rng.randint(0,465))
        drive(prepare(f'i2c_{i}',[step(image,arg=reg,drain=3,result=val)]),Bus(reg,val,stretch))
    for i in range(4):
        reg,val=rng.randrange(256),rng.randrange(256)
        retry=[step(image,arg=reg,drain=3,fault=True),step(image,arg=reg,drain=3,result=val)]
        drive(prepare(f'i2c_recovery_{i}',retry),Bus(reg,val,0,None if i==3 else i,i==3))


if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    LAB.mkdir(exist_ok=True)
    sp.run(['sha256sum','-c',OUT/'rtl.sha256'],cwd=ROOT,check=True)
    for fn in (uart,spi,i2c):
        fn()
        print(fn.__name__,sum(len(v['trials']) for k,v in records.items() if k.startswith(fn.__name__)),flush=True)
        (LAB/'result.json').write_text(json.dumps(dict(seed=SEED,records=records),indent=2)+'\n')
