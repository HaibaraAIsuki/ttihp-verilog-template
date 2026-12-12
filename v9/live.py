# SPDX-License-Identifier: Apache-2.0
"""Public-pin I2C controller, independent SPI source and UART checker."""
import random, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from bench import image, Bench

class Peers(Bench):
    def __init__(self,seq,period,seed,extended=False,warm=True):
        super().__init__(seq,3)
        self.period=period
        self.rng=random.Random(seed)
        self.extended=extended
        self.sample=0
        self.count=0
        self.cmd=0
        self.history=[]
        self.serial=bytearray()
        self.miso=self.control=0
        self.scl=self.sda=1
        self.maxstretch=0
        self.lo=period*53//100
        self.hi=period-self.lo
        if warm: self.warmup()

    def warmup(self):
        self.level(1,1,5200)
        assert self.history

    def level(self,sda,scl,n):
        for _ in range(n):
            previous=self.v>>16
            pads=(sda|scl<<1)&~(self.v>>8)
            self.v=self.tick(1,self.control|self.miso,pads&3)
            self.t+=1
            out=self.v>>16
            assert out&129==129 and not self.v&0xfcff, ('unexpected drive',self.t,hex(self.v))
            self.scl=int(bool(scl and not self.v&512))
            self.sda=int(bool(sda and not self.v&256))
            self.serial.append((out>>1)&1)
            if not out&8:
                if previous&8 or self.t==1:
                    self.count=self.cmd=0
                    self.sample=(self.rng.randrange(8192)<<3|1 if self.extended
                                 else self.rng.randrange(4096)<<4)
                if out&16 and not previous&16:
                    self.count+=1
                    self.cmd=self.cmd*2+((out>>2)&1)
                if not out&16 and self.count<16:
                    self.miso=((self.sample>>(15-self.count))&1)<<6
            elif not previous&8:
                assert (self.count,self.cmd)==(16,0xa500),(self.count,hex(self.cmd),self.t)
                self.history.append((self.t,self.sample))
        return self.sda

    def bit(self,level):
        self.level(level,0,self.lo)
        stretch=0
        self.level(level,1,1)
        while not self.scl:
            self.level(level,1,1)
            stretch+=1
            assert stretch<2100,('bus held',self.t)
        self.maxstretch=max(self.maxstretch,stretch)
        return self.level(level,1,self.hi-1)

    def start(self,repeated=False):
        if repeated:
            self.level(1,0,self.lo)
        assert self.level(1,1,self.hi)==1
        self.level(0,1,self.hi)

    def stop(self):
        self.level(0,0,self.lo)
        self.level(0,1,self.hi)
        assert self.level(1,1,self.period)==1

    def send(self,v,ack=True):
        for i in range(7,-1,-1):
            b=(v>>i)&1
            assert self.bit(b)==b,('contention',self.t)
        assert self.bit(1)==int(not ack),('ack',hex(v),self.t,ack)

    def recv(self,last=False):
        v=0
        for _ in range(8):
            v=2*v+self.bit(1)
        assert self.bit(int(last))==int(last)
        return v

    def write(self,ptr,v=None):
        self.start()
        self.send(0x90)
        self.send(ptr)
        if v is not None:
            self.send(v>>8)
            self.send(v&255)
        self.stop()

    def read(self,ptr=None,short=False):
        self.start()
        if ptr is not None:
            self.send(0x90)
            self.send(ptr)
            self.start(True)
        self.send(0x91)
        self.snap=self.t
        v=self.recv(short)
        if not short:
            v=(v<<8)|self.recv(True)
        self.stop()
        return v

    def check_uart(self):
        samples=[]
        p=0
        while True:
            p=self.serial.find(b'\x01\x00',p)
            if p<0 or p+2020>=len(self.serial):
                break
            word=0
            for off in (p+1,p+1+1000+6):
                f=self.serial[off+50:off+1000:100]
                assert f[0]==0 and f[-1]==1,('framing',off,f)
                word=word*256+sum(f[i+1]<<i for i in range(8))
            candidates=[v for t,v in self.history if t<=p+3][-2:]
            assert word in candidates,('UART pair',p,hex(word),candidates)
            samples.append((p,word))
            p+=1970
        assert len(samples)>2 and max(b[0]-a[0] for a,b in zip(samples,samples[1:]))<3100
        return len(samples)

def exercise(seq,period,seed,rounds=24):
    c=Peers(seq,period,seed)
    c.start()
    c.send(0x92,False)
    c.stop()
    assert c.read(1)==0x60a0
    assert c.read(2)==0x4b00
    assert c.read(3)==0x5000
    c.write(1,0x62b0)
    assert c.read(1)==0x62b0
    c.write(1,0x60a0)
    c.write(3,0x5a10)
    c.write(2,0xf550)
    assert c.read(3)==0x5a10
    c.write(2)
    assert c.read(short=True)==0xf5
    assert c.read()==0xf550
    c.control=4
    c.start()
    c.send(0x91,False)
    c.stop()
    c.control=0
    assert c.read(1)==0x60a0
    crossed=0
    max_age=0
    for i in range(rounds):
        c.level(1,1,c.rng.randrange(1000))
        v=c.read(0 if i==0 else None)
        candidates=[(t,w) for t,w in c.history if t<=c.snap+8]
        assert v in [w for t,w in candidates[-2:] if t<=c.snap+8 and
                     (t==candidates[-1][0] or candidates[-1][0]>=c.snap)], ('torn',c.snap,hex(v),candidates[-2:])
        when=max(t for t,w in candidates if w==v)
        max_age=max(max_age,c.snap-when)
        crossed+=int(any(c.snap+10<t<c.snap+period*16 for t,w in c.history))
    assert crossed
    c.control=16
    c.level(1,1,6000)
    t,val=c.history[-1]
    assert c.read()==val and c.read()==val and c.history[-1][0]==t
    c.control=0
    c.level(1,1,6000)
    assert c.history[-1][0]>t
    reports=c.check_uart()
    print('PASS',period,'ticks/bit',len(c.history),'SPI samples',reports,'UART pairs',
          crossed,'reads across updates, max age',max_age,'ticks, stretch',c.maxstretch)

def driver_profile(seq,period,seed):
    c=Peers(seq,period,seed,extended=True)
    c.control=8|16
    c.level(1,1,6000)
    sample=c.history[-1][1]
    assert c.read(0)==(sample<<1)&0xfff0
    config=c.read(1)
    assert config&0x600f==0x6000
    c.write(1,(config & ~0x8140)|0x0290)
    assert c.read(1)==0x62b0
    assert c.read(0)==sample
    for ptr,value in ((2,0xf588),(3,0x3008)):
        c.write(ptr,value)
    assert c.read(2)==0xf588 and c.read(3)==0x3008
    for _ in range(12):
        c.control=8
        c.level(1,1,c.rng.randrange(5200,16000))
        c.control=24
        c.level(1,1,5300)
        assert c.read(0)==c.history[-1][1]
    c.write(1,config)
    assert c.read(1)==config
    print('PASS TMP102 digital register profile',period,'ticks/bit, 12 and 13 bit, two thresholds')

if __name__=='__main__':
    seq=image('target','target','poller','uart')
    for period in (500,125,127):
        exercise(seq,period,901)
        driver_profile(seq,period,902)
