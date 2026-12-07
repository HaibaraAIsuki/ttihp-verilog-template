"""Fixed-tick SENT peer with a UART oracle for the decoded result."""
import random,hashlib,subprocess as sp,json,binascii,sys
from pathlib import Path
here=Path(__file__).resolve().parent
root=here.parents[2]
sys.path.insert(0,str(here.parent/'protocols'))
from l2 import tick,SDK,OUT
from run import assembler,sha
d=root/'runs/v8plus/sent'
d.mkdir(parents=True,exist_ok=True)
sp.run(['sha256sum','-c',OUT/'rtl.sha256'],cwd=root,check=True)
words=assembler.assemble((here/'rx.ppe').read_text(),encoder=assembler.encode_v6,limit=256)
check=binascii.crc_hqx(b''.join(x.to_bytes(2,'big') for x in words),65535)
(d/'sensor.hpp').write_text('constexpr ppe::u16 code[]={'+','.join(map(str,words))+'};\nconstexpr ppe::Image sensor={code,'+str(len(words))+','+str(check)+'};\n')
cross='riscv64-unknown-elf-'
sp.run([cross+'g++','-march=rv32i','-mabi=ilp32','-Os','-ffreestanding','-nostdlib','-fno-exceptions','-fno-rtti','-msmall-data-limit=0','-Wall','-Wextra','-Werror','-DHARTS=1','-DLANES=4','-I',SDK,'-I',root/'runs/v8/sdk','-I',d,'-T',SDK/'rv.ld',SDK/'crt.S',here/'sensor.cpp','-o',d/'fw.elf'],check=True)
sp.run([cross+'objcopy','-O','binary',d/'fw.elf',d/'fw.bin'],check=True)
data=(d/'fw.bin').read_bytes()
assert len(data)<=3584
boot=data.ljust(4096,b'\xa5')
(d/'boot.bin').write_bytes(boot)
wire=b''.join(boot[i:i+4][::-1] for i in range(0,4096,4))
packet=[128|int(i,16) for i in wire.hex()]+[144|int(i,16) for i in f'{binascii.crc_hqx(wire,65535):04x}']
rng=random.Random(1607)
def oracle(v):
    dividend=(5<<28)|(v<<4)
    for i in range(31,3,-1):
        if dividend&(1<<i):dividend^=29<<(i-4)
    return dividend
def trial(v,status,kind):
    nibbles=[status]+[int(c,16) for c in f'{v:06x}']+[oracle(v)]
    durations=[56]+[12+n for n in nibbles]
    code={'ok':0,'sync':2,'range':3,'truncated':4,'crc':5,'missing':6}[kind]
    if kind=='sync':durations[0]=54
    if kind=='range':durations[2]=11
    if kind=='crc':durations[-1]=12+(nibbles[-1]^1)
    if kind=='truncated':durations=durations[:5]
    edges=[0]
    for duration in durations:edges.append(edges[-1]+duration*150)
    times=[0]+[x+rng.randint(-45,45) for x in edges[1:]]
    lows=set() if kind=='missing' else {t for x in times for t in range(x,x+750)}
    for _ in range(3):tick(0,0,255)
    for _ in range(4):tick(1,0,255)
    for b in packet:assert tick(1,b,255)&65535==0
    tick(1,64,255)
    first=None;prior=1;uart=None;reply=[]
    for t in range(160000):
        raw=tick(1,0,251 if first is not None and t-first in lows else 255)
        st=raw>>16
        assert not raw&0xfe00 and st&0xd0==0xc0
        if first is None and st&4:first=t+30
        line=(raw&1) if raw&256 else 1
        if prior and not line and uart is None:uart=t;byte=0
        if uart is not None:
            delta=t-uart
            if delta%434==217:
                b=delta//434
                if b==0:assert not line
                elif b<9:byte|=line<<(b-1)
                else:assert line;reply.append(byte);uart=None
        prior=line
        if st&33:break
    expected=[code] if code else [0]+list(bytes.fromhex(''.join(f'{n:x}' for n in nibbles)))
    assert st==0xc1 and reply==expected and not raw&0xff00,(t,st,v,kind,reply,expected)
    return dict(value=v,status=status,kind=kind,cycles=t+1,edges=times,reply=reply)
cases=[trial(v,s,'ok') for v,s in [(0,0),(0xffffff,15),(0x123456,1),(0x123456,14)]+[(rng.randrange(1<<24),rng.randrange(16)) for _ in range(8)]]
for k in ('sync','range','truncated','crc','missing'):
    cases.append(trial(0x123456,3,k))
    cases.append(trial(0x123456,3,'ok'))
(here/'results.json').write_text(json.dumps(dict(seed=1607,words=len(words),boot=sha(d/'boot.bin'),hashes={p.name:sha(p) for p in [here/'rx.ppe',here/'sensor.cpp',here/'run.py',OUT/'rtl.sha256']},cases=cases),indent=2)+'\n')
print(len(cases),sum(c['cycles'] for c in cases))
