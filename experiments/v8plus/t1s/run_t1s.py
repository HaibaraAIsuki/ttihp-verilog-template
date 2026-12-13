"""LAN8670-style PLCA control and fixed-frame digital 10 Mb/s RMII TX profile."""
from pathlib import Path
import sys, zlib, itertools
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
sys.path.insert(0,str(HERE.parent/'protocols'))
from run import (OUT,SDK,Pins,compact,expand,assembler,sha,sp,random,binascii,Device,
                 mdio_decode,peripheral,json)
from l2 import tick
LAB=ROOT/'runs/v8plus/t1s'
SEED=0x8670


def image(packet):
    # Wait for 96 bit times of quiet at 50 MHz. Re-arm on carrier.
    seq=['DRIVE 7,0,7','quiet:','WAIT 3,0,512','COUNT 96','test:',
         'BRPIN 3,1,quiet','DELAY 3','LOOP test','BRPIN 3,1,quiet']
    symbols=[(b>>n)&3 for b in packet for n in range(0,8,2)]
    for k,run in itertools.groupby(symbols):
        duration=10*len(list(run))
        seq += [f'DRIVE 7,{4+k},7',f'DELAY {duration-1}']
    return '\n'.join(seq+['DRIVE 7,0,7','DELAY 10','END'])+'\n'


def firmware(d,cfg,packet):
    header=''
    table={}
    for name,src in [('control_write',peripheral.mdio_source(1,13,False)),('data_write',peripheral.mdio_source(1,14,False)),
                     ('data_read',peripheral.mdio_source(1,14,True)),('frame',image(packet))]:
        (d/f'{name}.ppe').write_text(src)
        w=assembler.assemble(src,encoder=assembler.encode_v6,limit=256)
        crc=binascii.crc_hqx(b''.join(i.to_bytes(2,'big') for i in w),65535)
        header+='static constexpr u16 '+name+'_data[]={'+','.join(map(str,w))+'};\n'
        header+=f'static constexpr Image {name}={{{name}_data,{len(w)},{crc}}};\n'
        table[name]=len(w)
    for name,v in cfg.items():
        header+=f'static constexpr unsigned {name}={int(v)};\n'
    (d/'profile.hpp').write_text(header)
    sp.run(['riscv64-unknown-elf-g++','-march=rv32i','-mabi=ilp32','-Os','-ffreestanding','-nostdlib',
            '-fno-exceptions','-fno-rtti','-fno-threadsafe-statics','-msmall-data-limit=0','-fno-use-cxa-atexit',
            '-Wall','-Wextra','-Werror','-fstack-usage','-DHARTS=1','-DLANES=4','-I',SDK,'-I',d,'-T',SDK/'rv.ld',
            SDK/'crt.S',HERE/'control.cpp','-o',d/'fw.elf'],check=True,cwd=d)
    sp.run(['riscv64-unknown-elf-objcopy','-O','binary',d/'fw.elf',d/'fw.bin'],check=True)
    data=(d/'fw.bin').read_bytes()
    assert len(data)<=3584
    boot=data.ljust(4096,b'\xa5')
    (d/'boot.bin').write_bytes(boot)
    wire=b''.join(boot[i:i+4][::-1] for i in range(0,4096,4))
    return wire+binascii.crc_hqx(wire,65535).to_bytes(2,'big'),table


class Phy:
    def __init__(self,cfg,lag,fault):
        self.cfg=cfg
        self.lag=lag
        self.fault=fault
        self.reg={0xca01:0,0xca02:0x08ff,0xca04:32,0xca05:128}
        self.pointer=None
        self.mode=None
        self.polls=0
        self.log=[]
        self.pst=False
    def begin(self):
        self.device=Device('write',1,14,0,None)
    def apply(self,t):
        dev=self.device
        dev.inspect(t)
        if len(dev.requests)==46 and dev.last and dev.kind=='write':
            # Decode the wire before offering the response on turnaround.
            dec=int(''.join(map(str,dev.requests[32:])),2)
            if dec>>10==6:
                assert dec&1023==(1<<5|14) and self.mode==1
                dev.kind='read'
                if self.fault=='absent':
                    dev.failure='absent'
                    self.fault=None
                elif self.pointer==0xca03:
                    self.polls+=1
                    self.pst=bool(self.reg[0xca01]&0x8000 and self.polls>self.lag)
                    dev.value=0x8000 if self.pst else 0
                else:
                    dev.value=self.reg[self.pointer]
                    if self.fault=='corrupt':
                        dev.value^=1
                        self.fault=None
    def finish(self,n):
        p=self.device
        rd=p.kind=='read'
        reg=int(''.join(map(str,p.requests[41:46])),2)
        assert reg in (13,14)
        val=p.value if rd else int(''.join(map(str,p.requests[48:64])),2)
        mdio_decode(p.rows,1,reg,rd,val,p.failure)
        clocks=[k for (_,a,_,_),(k,b,oe,_) in zip(p.rows,p.rows[1:]) if b&oe&1 and not a&1]
        assert all(50<=y-x<=52 for x,y in zip(clocks,clocks[1:]))
        if not rd:
            if reg==13:
                assert val in (31,0x401f)
                self.mode=val>>14
            elif self.mode==0:
                assert val in self.reg or val==0xca03
                self.pointer=val
            else:
                assert self.mode==1 and self.pointer in self.reg
                if self.pointer!=0xca01:assert self.reg[0xca01]==0
                if self.pointer==0xca01 and val:
                    assert val==0x8000 and self.reg[0xca02]==self.cfg['nodes']*256+self.cfg['id']
                    assert self.reg[0xca04]==32 and self.reg[0xca05]==self.cfg['burst']
                self.reg[self.pointer]=val
        self.log.append([n,reg,'R' if rd else 'W',val,self.pointer,p.failure])


def scenario(i,node,count,extra,lag,fault,pattern,rng):
    cfg=dict(id=node,nodes=count,burst=(extra<<8)|255,retry_config=bool(fault),
             expect_no_beacon=lag>=3,retry_carrier=pattern=='stuck')
    d=LAB/str(i)
    d.mkdir(exist_ok=True)
    # One compact frame per test. Frame bytes and FCS are prepared off-chip.
    body=b'\xff'*6+bytes.fromhex('02000000000188b5')+rng.randbytes(4)+bytes(42)
    assert len(body)==60
    packet=b'\x55'*7+b'\xd5'+body+zlib.crc32(body).to_bytes(4,'little')
    cmds,table=firmware(d,cfg,packet)
    for rst in (0,0,1,1,1,1):assert not tick(rst,0,255)&0xff00
    for j,b in enumerate(cmds):
        for nib in (b>>4,b&15):
            raw=tick(1,(128 if j<4096 else 144)|nib,255)
            assert not raw&0xa0ff00
    assert raw>>16==0x51 and tick(1,64,255)>>16==0xc0
    phy=Phy(cfg,lag,fault)
    t=Pins()
    prev=0
    t.signal=127
    txmode=False
    attempt=0
    starts=[]
    busy_ticks=[]
    fault_ticks=[]
    for n in range(1,2_000_001):
        raw=tick(1,0,t.signal)
        status=raw>>16
        assert status&0xd0==0xc0,(i,n,hex(raw),phy.log[-2:])
        t.time=n
        if status&4 and not prev&4:
            txmode=phy.pst
            if txmode:
                attempt+=1
                begin=n
                symbols=[]
                last_busy=None
            else:phy.begin()
        if (status|prev)&4:
            if txmode:
                assert not raw&0xd500
                oe=compact(raw>>9)
                val=compact(raw>>1)
                assert oe in (0,7)
                age=n-begin
                carrier=attempt==1 and ((pattern=='stuck' and age<900) or
                    (pattern=='late' and 320<=age<420) or (pattern=='busy' and age<300))
                if carrier:last_busy=n
                t.signal=127|(128*int(carrier))
                if val&4:
                    assert not carrier and oe==7
                    if not symbols:
                        assert n-(last_busy or begin)>=480
                        starts.append(n)
                    symbols.append(val&3)
                elif symbols:assert len(symbols)==2880
            else:
                assert not raw&0xfa00
                t.state=compact(raw)|(compact(raw>>8)<<8)
                phy.apply(t)
                t.signal&=127
        if not status&4 and prev&4:
            if status&8:fault_ticks.append(n)
            if txmode:
                busy_ticks.append([begin,last_busy,n])
                if cfg['retry_carrier'] and attempt==1:
                    assert status&8 and not symbols
                else:
                    assert not status&8 and len(symbols)==2880
                    assert all(len(set(symbols[j:j+10]))==1 for j in range(0,2880,10))
                    frame=bytes(sum(symbols[j+k*10]<<(2*k) for k in range(4)) for j in range(0,2880,40))
                    assert frame[:8]==bytes.fromhex('55555555555555d5') and frame[8:-4]==body
                    assert zlib.crc32(frame[8:])==0x2144df1c
            else:phy.finish(n)
            t.signal=127
        if status&0x21:break
        prev=status
    assert status==0xc1 and not raw&0xffff,(n,hex(raw))
    assert len(starts)==(0 if lag>=3 else extra+1)
    assert len(fault_ticks)==int(fault=='absent')+int(pattern=='stuck')
    assert phy.polls==min(3,lag+1) and not phy.fault
    assert phy.reg[0xca01]==(0 if lag>=3 else 32768)
    gaps=[b-a-2880 for a,b in zip(starts,starts[1:])]
    assert all(480<=g<=1275 for g in gaps),gaps
    print(i,n,len(phy.log),starts,gaps,fault_ticks,flush=True)
    result=dict(config=cfg,beacons_delayed_polls=lag,injected=fault,carrier=pattern,
                boot=sha(d/'boot.bin'),profile=sha(d/'profile.hpp'),words=table,
                size=(d/'fw.bin').stat().st_size,clocks=n,mdio=phy.log,tx_starts=starts,
                fault_ticks=fault_ticks,ifg=gaps,busy_windows=busy_ticks,expected_frame=packet.hex())
    (d/'result.json').write_text(json.dumps(result,indent=2)+'\n')
    return result


if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    LAB.mkdir(exist_ok=True)
    sp.run(['sha256sum','-c',OUT/'rtl.sha256'],cwd=ROOT,check=True)
    assert sha(OUT/'cplus.so')==json.loads((OUT/'results.json').read_text())['inputs'][str((OUT/'cplus.so').relative_to(ROOT))]
    rng=random.Random(SEED)
    cases=[(0,2,0,0,None,'idle'),(1,2,1,1,None,'busy'),(254,255,1,2,None,'late'),
           (0,8,1,3,None,'idle'),(3,8,0,0,'absent','idle'),(0,4,1,0,'corrupt','late'),
           (5,6,1,0,None,'stuck')]
    for _ in range(4):
        count=rng.randint(2,254)
        cases.append((rng.randrange(count),count,rng.randrange(2),rng.randrange(3),None,rng.choice(['busy','idle','late'])))
    results=[scenario(i,*c,rng) for i,c in enumerate(cases)]
    sources=[HERE/'run_t1s.py',HERE/'control.cpp',OUT/'cplus.so',OUT/'rtl.sha256',SDK/'ppe.hpp',SDK/'crt.S',SDK/'rv.ld',
             HERE.parent/'protocols/run.py',HERE.parent/'protocols/l2.py',*[ROOT/'experiments/v7_peripherals'/p for p in ('firmware.py','test_top.py','checks.py')]]
    report={'seed':SEED,'sha256':{str(p.relative_to(ROOT)):sha(p) for p in sources},'cases':results}
    (HERE/'evidence.json').write_text(json.dumps(report,indent=2)+'\n')
