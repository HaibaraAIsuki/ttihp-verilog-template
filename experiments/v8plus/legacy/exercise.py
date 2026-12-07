"""Public TTL-level simulation only. C+ example images for matrix rows 04, 05 and 10."""
from pathlib import Path
import sys, random, subprocess as sp, json, binascii
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
PROTO=HERE.parent/'protocols'
sys.path.insert(0,str(PROTO))
from run import (OUT, SDK, sha, step, firmware, ROM, ref_crc, peripheral, Device,
                 ws_decode, compact, Pins)
from l2 import tick
from verification.protocols import TAP

LAB=ROOT/'runs/v8plus/legacy'
SEED=0x81C04
LIMIT=450000
records={}

def prepare(name,steps,rom=False):
    d=LAB/name
    d.mkdir(parents=True,exist_ok=True)
    if rom or name.startswith('jtag_'):
        words,text=steps[0]
        h='struct Step {Image image; unsigned arg,drain,push,pop,expected,rounds,fault,pec,badpec; u8 tx[2],rx[8];};\n'
        h+='static constexpr u16 words0[]={'+','.join(map(str,words))+'};\n'
        (d/'case.hpp').write_text(h+'static constexpr Step steps[]={{'+text%0+'}};\n')
        sp.run(['riscv64-unknown-elf-g++','-march=rv32i','-mabi=ilp32','-Os','-ffreestanding','-nostdlib',
                '-fno-exceptions','-fno-rtti','-fno-threadsafe-statics','-msmall-data-limit=0','-fno-use-cxa-atexit',
                '-Wall','-Wextra','-Werror','-DHARTS=1','-DLANES=4','-I',SDK,'-I',d,'-T',SDK/'rv.ld',
                SDK/'crt.S',HERE/('rom.cpp' if rom else 'scan.cpp'),'-o',d/'firmware.elf'],check=True,cwd=d)
        sp.run(['riscv64-unknown-elf-objcopy','-O','binary',d/'firmware.elf',d/'firmware.bin'],check=True)
        data=(d/'firmware.bin').read_bytes()
        assert len(data)<=3584
        blob=data.ljust(4096,b'\xa5')
        (d/'boot.bin').write_bytes(blob)
    else:
        blob=firmware(d,steps)
    wire=b''.join(blob[i:i+4][::-1] for i in range(0,4096,4))
    packet=wire+binascii.crc_hqx(wire,65535).to_bytes(2,'big')
    controls=bytes((128 if i<4096 else 144)|v for i,b in enumerate(packet) for v in (b>>4,b&15))
    records[name]=dict(boot=sha(d/'boot.bin'),image=sha(d/'case.hpp'),words=[len(x[0]) for x in steps],trials=[])
    return name,controls

def drive(profile,peer,kind='normal',expect=0xc1,faults=0):
    name,controls=profile
    for rst in (0,0,1,1,1,1):
        assert not tick(rst,0,255)&0xff00
    for ui in controls:
        raw=tick(1,ui,255)
        assert not raw&0xa0ff00
    assert raw>>16==0x51 and tick(1,64,255)>>16==0xc0
    t=Pins()
    edges=[]
    prev=None
    faults_seen=0
    for n in range(1,LIMIT+1):
        raw=tick(1,0,t.signal)
        status=raw>>16
        assert not raw&0xaa00 and status&0xd0==0xc0,(name,n,hex(raw))
        if status&8 and not (prev or 0)&0x80000:faults_seen+=1
        if prev!=raw:edges.append((n,raw))
        prev=raw
        t.state=compact(raw)|(compact(raw>>8)<<8)
        t.time=n
        if peer.inspect(t):
            assert expect==0 and t.state>>8
            assert tick(0,0,255)==0
            status=0
            break
        if status&0x21:
            assert t.state==0
            break
    else:raise AssertionError((name,kind,'deadline'))
    assert status==expect and faults_seen==faults,(name,kind,n,hex(status),faults_seen)
    info=peer.verify()
    trials=records[name]['trials']
    edgefile=LAB/name/f'transitions{len(trials)}.json'
    edgefile.write_text(json.dumps(edges)+'\n')
    trials.append(dict(kind=kind,clocks=n,status=hex(status),faults=faults_seen,
                       transitions=sha(edgefile),observation=info))

class Wire:
    def __init__(self,rom,seed,presence,behavior='ok',launch=None):
        self.p=ROM(rom,random.Random(seed),presence,behavior,launch)
        self.behavior=behavior
        self.seed=seed

    def inspect(self,t):
        self.p.inspect(t)

    def verify(self):
        p=self.p
        if self.behavior=='absent':
            assert p.edge==1 and p.command==0 and len(p.lows)==1
        else:
            assert p.edge==73 and p.command==0x33
            assert p.lows[1:9]==[300,300,3150,3150]*2 and p.lows[9:]==[100]*64
            periods=[b-a for a,b in zip(p.falls[1:],p.falls[2:])]
            assert min(periods)>=3500 and max(periods)<=3510,(min(periods),max(periods))
        return dict(rom=p.rom.hex(),fifth=p.rom[4],residue=ref_crc(p.rom),presence=p.presence,
                    launch=p.launch,seed=self.seed,edges=p.edge,reset=p.lows[0],
                    periods=None if p.edge==1 else [min(periods),max(periods)])

def onewire():
    rng=random.Random(SEED+4)
    src=(ROOT/'programs/onewire_read_rom.ppe').read_text()
    assert src.count('DELAY 2772')==1
    src=src.replace('DELAY 2772','DELAY 2773')
    (LAB/'onewire.ppe').write_text(src)
    for i in range(12):
        identity=bytearray([0x28]+[rng.randrange(256) for _ in range(6)])
        if i<4:identity[4]=[0,255,0x55,0xaa][i]
        rom=bytes(identity)+bytes([ref_crc(identity)])
        profile=prepare(f'onewire_{i}',[step(src,drain=1,pop=rom)],True)
        if i==0:
            drive(profile,Wire(rom,0,(1600,5600),'absent'),'absent',0xe8,1)
        if i==1:
            corrupt=rom[:-1]+bytes([rom[-1]^1])
            drive(profile,Wire(corrupt,1,(1600,5600)),'bad_crc',0xe0)
        if i==2:
            wrong=bytearray(identity)
            wrong[4]=0
            wrong=bytes(wrong)+bytes([ref_crc(wrong)])
            drive(profile,Wire(wrong,2,(1600,5600)),'valid_crc_wrong_fifth',0xe0)
        presence=[(750,3000),(3000,12000)][i] if i<2 else (rng.randint(800,2980),rng.randint(3100,11900))
        drive(profile,Wire(rom,rng.getrandbits(32),presence,launch=[20,690][i] if i<2 else None),
              'recovery' if i<3 else 'normal')
        print('1-Wire',i,flush=True)


def scan(irlen,drlen,op,tx):
    # TMS reset, idle, select DR then IR, capture IR and enter shift IR.
    bits=[(v,0,False) for v in [1]*5+[0,1,1,0,0]]
    bits += [(int(i==irlen-1),op>>i&1,False) for i in range(irlen)]
    bits += [(v,0,False) for v in [1,1,0,0]]
    bits += [(int(i==drlen-1),tx>>i&1,True) for i in range(drlen)]
    bits += [(1,0,False),(0,0,False)]
    lines=[]
    count=0
    for tms,tdi,sample in bits:
        lines+=[f'DRIVE 7,{tms*2+tdi*4},7']
        if sample:
            lines+=['DELAY 48','SAMPLE 3,LSB']
            count+=1
        else:lines+=['DELAY 49']
        lines+=['DRIVE 1,1,1']
        if sample and (count%8==0 or count==drlen):
            lines+=['RXPUT 128','DELAY 48']
        else:lines+=['DELAY 49']
    return '\n'.join(lines+['DRIVE 1,0,1','DELAY 49','END'])+'\n'


class Tap:
    def __init__(self,ir,dr,op,tx,reply,initial,lag,cut=None):
        self.ir,self.dr,self.op,self.tx,self.reply=ir,dr,op,tx,reply
        self.initial=self.state=initial
        self.lag=lag
        self.cut=cut
        self.old=0
        self.shift=0
        self.times=[]
        self.tdo=1
        self.due=-1
        self.left=[]
        self.right=[]
        self.updates=[]

    def inspect(self,t):
        oe=t.state>>8
        assert oe in (0,7)
        clock=t.state&1
        if clock!=self.old:
            self.times.append(t.time)
            if clock:
                tms=(t.state>>1)&1
                tdi=(t.state>>2)&1
                if len(self.times)<=9:assert tms
                if self.state=='capture_ir': self.shift=1
                if self.state=='capture_dr': self.shift=self.reply
                if self.state=='shift_ir':
                    self.left.append(tdi)
                    self.shift=(self.shift>>1)|(tdi<<(self.ir-1))
                if self.state=='shift_dr':
                    self.right.append(tdi)
                    self.shift=(self.shift>>1)|(tdi<<(self.dr-1))
                self.state=TAP[self.state][tms]
                if self.state=='reset':
                    self.updates.clear()
                    self.left.clear()
                    self.right.clear()
                if len(self.times)==9:assert self.state=='reset'
                if self.cut and len(self.times)==2*self.cut-1:return True
            else:
                if self.state in ('shift_ir','shift_dr'):
                    self.due=t.time+self.lag
                if self.state in ('update_ir','update_dr'):
                    self.updates.append((self.state,self.shift))
            self.old=clock
        if t.time==self.due:self.tdo=self.shift&1
        t.pins(7|(self.tdo<<3))

    def verify(self):
        assert all(b-a==50 for a,b in zip(self.times,self.times[1:]))
        if not self.cut:
            assert self.state=='idle' and len(self.times)==2*(16+self.ir+self.dr)
            assert self.updates==[('update_ir',self.op),('update_dr',self.tx)],self.updates
            assert len(self.left)==self.ir and len(self.right)==self.dr
        return dict(ir=self.ir,dr=self.dr,opcode=self.op,tx=self.tx,reply=self.reply,lag=self.lag,
                    initial=self.initial,terminal=self.state,updates=self.updates,cut=self.cut,
                    half_period=50,edges=len(self.times))


def jtag():
    rng=random.Random(SEED+5)
    for i,initial in enumerate(TAP):
        ir=[2,4,5,8][i%4]
        dr=[1,7,8,13,16,20,24,32][i%8]
        # Avoid scans that would exceed the single 256-word PPE bank.
        if dr==32:ir=2
        op=rng.randint(1,(1<<ir)-2)
        tx=rng.getrandbits(dr)
        reply=rng.getrandbits(dr)
        lag=[0,45,46][i] if i<3 else rng.randrange(45)
        script=scan(ir,dr,op,tx)
        # For a partial final byte the shift register retains some old bits.
        expect=[]
        reg=0
        for bit in range(dr):
            reg=reg>>1|((reply>>bit&1)<<7)
            if (bit+1)%8==0 or bit+1==dr:expect.append(reg)
        label=f'jtag_{i}'
        profile=prepare(label,[step(script,pop=bytes(expect))])
        (LAB/label/'scan.ppe').write_text(script)
        args=ir,dr,op,tx
        if i in (1,2,6,7):
            cut=11 if i==1 else (14+ir+dr//2)
            aborted=Tap(*args,reply,initial,lag,cut)
            drive(profile,aborted,'abort',0)
            initial=aborted.state
        if i in (3,5):
            drive(profile,Tap(*args,reply^1,initial,lag),'wrong_tdo',0xe0)
            initial='idle'
        drive(profile,Tap(*args,reply,initial,lag),'recovery' if i in (1,2,3,5,6,7) else 'normal')
        print(label,flush=True)


class Pixels:
    def __init__(self,payload,missing,cut):
        self.d=Device('ws',0,0,0,None)
        self.payload=payload
        self.missing=missing
        self.cut=cut
        self.rise=[]
        self.fall=[]
        self.last=0

    def inspect(self,t):
        self.d.inspect(t)
        v=t.state&1
        if v!=self.last:
            (self.rise if v else self.fall).append(t.time)
            self.last=v
        if self.cut and v and len(self.rise)==self.cut and t.time==self.rise[-1]+5:return True

    def verify(self):
        expected=self.payload[:3-self.missing]
        rows=self.d.rows
        active=[t for t,_,oe,_ in rows if oe]
        pre=self.rise[0]-active[0]
        assert pre>=15000
        if self.cut:
            assert len(self.rise)==self.cut and len(self.fall)==self.cut-1
        else:
            assert ws_decode(rows,expected,not self.missing)==expected.hex()
        highs=[b-a for a,b in zip(self.rise,self.fall)]
        lows=[b-a for a,b in zip(self.fall,self.rise[1:])]
        bits=[int(c) for v in expected for c in f'{v:08b}']
        assert highs==[31 if bit else 16 for bit in bits[:len(highs)]],highs
        if not self.cut and not self.missing:
            assert rows[-1][0]-self.fall[-1]>=15000
        return dict(grb=expected.hex(),cut=self.cut,missing=self.missing,edges=len(self.rise),
                    highs=sorted(set(highs)),lows=sorted(set(lows)),pre=pre,
                    post=None if self.cut else rows[-1][0]-self.fall[-1])


def ws2812b():
    rng=random.Random(SEED+10)
    for i,v in enumerate([0,0xffffff,0x00ff00,0xff0000,0x0000ff,0x55aa81]+[rng.getrandbits(24) for _ in range(10)]):
        data=v.to_bytes(3,'big')
        for m in ([2,1,0] if i==5 else [0]):
            label=f'ws2812b_{i}_{m}'
            profile=prepare(label,[step(peripheral.ws_source(),arg=data[0],push=data[1:3-m],fault=bool(m))])
            if i<4:drive(profile,Pixels(data,0,[1,8,16,24][i]),'abort',0)
            drive(profile,Pixels(data,m,0),'underrun' if m else ('recovery' if i in (0,1,2,3,5) else 'normal'),
                  expect=0xc1,faults=int(bool(m)))
            print(label,flush=True)


if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    LAB.mkdir(exist_ok=True,parents=True)
    sp.run(['sha256sum','-c',OUT/'rtl.sha256'],cwd=ROOT,check=True)
    for fn in (onewire,jtag,ws2812b):
        if len(sys.argv)>1 and fn.__name__ not in sys.argv[1:]:continue
        records.clear()
        fn()
        (LAB/(fn.__name__+'.json')).write_text(json.dumps(records,indent=2)+'\n')
