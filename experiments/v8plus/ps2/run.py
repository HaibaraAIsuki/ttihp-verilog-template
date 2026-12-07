"""Device-to-host PS/2 peer. All stimulus and observation use TT pins."""
import sys,random,subprocess as sp,json,binascii,hashlib
from pathlib import Path
here=Path(__file__).resolve().parent
root=here.parents[2]
sys.path.insert(0,str(here.parent/'protocols'))
from l2 import tick,SDK,OUT
from run import assembler,sha
base=root/'runs/v8plus/ps2'
base.mkdir(exist_ok=True,parents=True)
sp.run(['sha256sum','-c',OUT/'rtl.sha256'],cwd=root,check=True)
words=assembler.assemble((here/'device.ppe').read_text(),encoder=assembler.encode_v6,limit=256)
crc=binascii.crc_hqx(b''.join(x.to_bytes(2,'big') for x in words),65535)
def build(v):
    d=base/str(v)
    d.mkdir(exist_ok=True)
    (d/'image.hpp').write_text('constexpr u16 code[]={'+','.join(map(str,words))+'};\nconstexpr Image program={code,'+str(len(words))+','+str(crc)+'};\nconstexpr unsigned value='+str(v)+';\n')
    cross='riscv64-unknown-elf-'
    sp.run([cross+'g++','-march=rv32i','-mabi=ilp32','-Os','-ffreestanding','-nostdlib','-fno-exceptions','-fno-rtti','-msmall-data-limit=0','-Wall','-Wextra','-Werror','-DHARTS=1','-DLANES=4','-I',SDK,'-I',d,'-T',SDK/'rv.ld',SDK/'crt.S',here/'device.cpp','-o',d/'fw.elf'],check=True)
    sp.run([cross+'objcopy','-O','binary',d/'fw.elf',d/'fw.bin'],check=True)
    data=(d/'fw.bin').read_bytes()
    assert len(data)<=3584
    boot=data.ljust(4096,b'\xa5')
    (d/'boot.bin').write_bytes(boot)
    wire=b''.join(boot[i:i+4][::-1] for i in range(0,4096,4))
    packet=[128|int(i,16) for i in wire.hex()]+[144|int(i,16) for i in f'{binascii.crc_hqx(wire,65535):04x}']
    return packet,sha(d/'boot.bin')
def trial(v,kind):
    boot,digest=build(v)
    for _ in range(3):assert tick(0,0,255)==0
    for _ in range(4):tick(1,0,255)
    for b in boot:assert not tick(1,b,255)&0xffff
    tick(1,64,255)
    prev=255; edges=[]; levels=[]; last_data=0;hold=0; errors=0;last_status=0;inject=False
    for t in range(150000):
        ext=254 if hold>0 or (kind=='inhibit' and not errors) else 255
        hold=max(hold-1,0)
        raw=tick(1,0,ext)
        status=raw>>16
        oe=(raw>>8)&255
        assert not raw&255 and not oe&0xfa and status&0xd0==0xc0
        line=ext&~oe
        if status&8 and not last_status&8:
            errors+=1
            assert not oe
            edges=[];levels=[]
        if (line^prev)&4:last_data=t
        if prev&1 and not line&1 and oe&1:
            assert t-last_data>=990
            edges.append(t);levels.append((line>>2)&1)
            if kind=='interrupt' and len(edges)==4 and not inject:
                hold=2100;inject=True
        if not prev&1 and line&1 and edges and not errors and not inject:
            assert t-edges[-1]==2000
        prev=line;last_status=status
        if status&0x21:break
    assert status==0xc1 and not oe and len(edges)==11 and errors==(kind!='normal'),(v,kind,t,status,levels,errors)
    assert all(b-a==4000 for a,b in zip(edges,edges[1:])),edges
    assert levels[0]==0 and levels[-1]==1 and sum(levels[1:10])%2==1
    assert sum(bit<<i for i,bit in enumerate(levels[1:9]))==v
    return dict(byte=v,kind=kind,clocks=t+1,boot=digest,faults=errors,falling_edges=edges)
rng=random.Random(90210)
cases=[trial(v,'normal') for v in [0,255,85,170]+[rng.randrange(256) for _ in range(8)]]
cases.extend([trial(165,'inhibit'),trial(60,'interrupt')])
report=dict(seed=90210,words=len(words),sources={s.name:sha(s) for s in [here/'device.cpp',here/'device.ppe',here/'run.py',OUT/'rtl.sha256']},cases=cases)
(here/'results.json').write_text(json.dumps(report,indent=2)+'\n')
print(len(cases),sum(x['clocks'] for x in cases))
