"""Verify bidirectional keyboard commands at public TT pins only."""
import sys, random, json, binascii, subprocess as sp
from pathlib import Path
here=Path(__file__).resolve().parent
root=here.parents[2]
sys.path.insert(0,str(here.parent/'protocols'))
from l2 import tick, SDK, OUT
from run import assembler, sha
base=root/'runs/v8plus/ps2host'
tx=here.parent/'ps2/device.ppe'
rx=here/'receive.ppe'
seed=0xFE12
deadline=650000

def image(name,p):
    words=assembler.assemble(p.read_text(),encoder=assembler.encode_v6,limit=256)
    crc=binascii.crc_hqx(b''.join(x.to_bytes(2,'big') for x in words),65535)
    return (f'constexpr u16 {name}_words[]={{'+','.join(map(str,words))+'};\n'
            f'constexpr Image {name}={{{name}_words,{len(words)},{crc}}};\n')


def build(d,initial):
    d.mkdir(exist_ok=True,parents=True)
    (d/'images.hpp').write_text(image('tx',tx)+image('rx',rx)+f'constexpr u8 initial={initial};\n')
    sp.run(['riscv64-unknown-elf-g++','-march=rv32i','-mabi=ilp32','-Os','-ffreestanding','-nostdlib',
            '-fno-exceptions','-fno-rtti','-msmall-data-limit=0','-Wall','-Wextra','-Werror','-DHARTS=1',
            '-DLANES=4','-I',SDK,'-I',d,'-T',SDK/'rv.ld',SDK/'crt.S',here/'keyboard.cpp','-o',d/'fw.elf'],check=True)
    sp.run(['riscv64-unknown-elf-objcopy','-O','binary',d/'fw.elf',d/'fw.bin'],check=True)
    payload=(d/'fw.bin').read_bytes()
    assert len(payload)<=3584
    boot=payload.ljust(4096,b'\xa5')
    (d/'boot.bin').write_bytes(boot)
    wire=b''.join(boot[i:i+4][::-1] for i in range(0,4096,4))
    return [128|int(v,16) for v in wire.hex()]+[144|int(v,16) for v in f'{binascii.crc_hqx(wire,65535):04x}']


class Host:
    def __init__(self,stream):
        for _ in range(3):assert tick(0,0,255)==0
        for _ in range(4):assert not tick(1,0,255)&0xffff
        for ui in stream:
            raw=tick(1,ui,255)
            assert not raw&0xa0ffff
        assert raw>>16==0x51 and tick(1,64,255)==0xc00000
        self.t=0
        self.oe=self.low=0
        self.status=0xc0
        self.events=[]
        self.last=-1
        self.data_change=0

    def advance(self,n=1,stable=None):
        for _ in range(n):
            self.t+=1
            assert self.t<deadline
            raw=tick(1,0,255&~(self.low|self.oe))
            self.oe=raw>>8&255
            self.status=raw>>16
            assert not raw&255 and not self.oe&~5 and self.status in (0xc0,0xc4,0xc1),(self.t,hex(raw))
            if stable is not None:assert self.oe==stable,(self.t,self.oe,stable)
            sample=raw|(self.low<<24)
            if sample!=self.last:
                if self.last>=0 and (sample^self.last)&0x400:self.data_change=self.t
                self.events.append((self.t,sample))
                self.last=sample

    def clock(self,low):
        start=self.t
        while bool(self.oe&1)!=low:
            self.advance()
            assert self.t-start<=24000,('clock timeout',self.t,self.events[-12:])
        return self.t

    def receive(self,want):
        assert not self.low
        edges=[]
        bits=[]
        for bit in range(11):
            edges.append(self.clock(True))
            assert self.t-self.data_change>=990
            bits.append(int(not self.oe&4))
            assert self.clock(False)-edges[-1]==2000
        assert all(b-a==4000 for a,b in zip(edges,edges[1:]))
        assert bits[0]==0 and bits[-1]==1 and sum(bits[1:10])%2==1
        got=sum(v<<j for j,v in enumerate(bits[1:9]))
        assert got==want and self.oe==0,(hex(want),hex(got))
        return got

    def command(self,byte,bad,hold,lag,preface):
        # The host does not clock the word. It observes each falling edge
        # before changing DATA during the low half of the device clock.
        self.advance(8000,0)
        if preface:
            self.low=1
            self.advance(preface,0)
            self.low=0
            self.advance(6000,0)
        self.low=1
        self.advance(hold-500,0)
        self.low=5
        self.advance(500,0)
        self.low=4
        released=self.t
        parity=1-(byte.bit_count()&1)
        cells=[byte>>j&1 for j in range(8)]+[parity^bad,1]
        edges=[]
        for data in cells:
            fall=self.clock(True)
            assert self.oe==1
            edges.append(fall)
            self.advance(lag,1)
            self.low=0 if data else 4
            assert self.clock(False)-fall==2000 and not self.oe
        assert self.low==0
        before=self.t
        self.advance(999,0)
        self.advance(1,4)
        ack=self.clock(True)
        edges.append(ack)
        assert self.oe==5 and ack-before==2000
        assert self.clock(False)-ack==2000 and self.oe==4
        self.advance(999,4)
        self.advance(1,0)
        assert all(b-a==4000 for a,b in zip(edges,edges[1:])),edges
        assert 990<=edges[0]-released<=1020
        return dict(command=byte,bad_parity=bad,inhibit=hold,lag=lag,inhibit_only=preface,
                    first_clock=edges[0]-released,ack_at=ack)


def run():
    if not __debug__:raise RuntimeError('assertions required')
    sp.run(['sha256sum','-c',OUT/'rtl.sha256'],cwd=root,check=True)
    rng=random.Random(seed)
    trials=[]
    values=[0,255,85,170]+rng.sample(range(1,221),8)
    for i,initial in enumerate(values+values[:4]):
        d=base/str(i)
        host=Host(build(d,initial))
        actual=[host.receive(initial)]
        results=[]
        # Corrupting Echo or Resend must cause a device FE request. The
        # subsequent valid FE must retrieve the earlier, non-FE byte.
        seq=[(0xee if i%2 else 0xfe,1,0xfe),(0xfe,0,initial),(0xee,0,0xee),(0xfe,0,0xee)]
        if i>=12:
            # Same boot bytes as trials 0..3, different command order. After
            # Echo the previous non-FE response is EE, not the initial byte.
            seq=[(0xee,0,0xee),(0xfe,0,0xee),(0xee,1,0xfe),(0xfe,0,0xee)]
            assert sha(d/'boot.bin')==trials[i-12]['hashes']['boot.bin']
        for j,(cmd,bad,expect) in enumerate(seq):
            hold=[5000,10000,rng.randint(5001,9500),6000][j]
            lag=[100,1500,1000,rng.randint(200,1400)][j]
            preface=[0,2000,7000,0][j]
            results.append(host.command(cmd,bad,hold,lag,preface))
            actual.append(host.receive(expect))
        while host.status!=0xc1:host.advance(1,0)
        (d/'events.json').write_text(json.dumps(host.events)+'\n')
        info=dict(initial=initial,clocks=host.t,replies=actual,requests=results,
                  hashes={name:sha(d/name) for name in ['boot.bin','images.hpp','events.json']})
        print(i,host.t,actual,flush=True)
        trials.append(info)
    files=[tx,rx,here/'keyboard.cpp',here/'run.py',SDK/'ppe.hpp',SDK/'crt.S',SDK/'rv.ld',
           root/'tools/assembler.py',OUT/'cplus.so']
    result=dict(seed=seed,clock_hz=50000000,deadline=deadline,trials=trials,
                clocks=sum(t['clocks'] for t in trials),
                rtl={s.split()[1]:s.split()[0] for s in (OUT/'rtl.sha256').read_text().splitlines()},
                sources={str(f.relative_to(root)):sha(f) for f in files})
    (base/'result.json').write_text(json.dumps(result,indent=2)+'\n')

if __name__=='__main__':run()
