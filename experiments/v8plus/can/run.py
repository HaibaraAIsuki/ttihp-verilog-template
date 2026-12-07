"""Independent classical CAN / CAN FD peer with a UART oracle for the decoded result."""
import random,hashlib,subprocess as sp,json,binascii,sys
from pathlib import Path
here=Path(__file__).resolve().parent
root=here.parents[2]
sys.path.insert(0,str(here.parent/'protocols'))
from l2 import tick,SDK,OUT
from run import assembler,sha
d=root/'runs/v8plus/can'
d.mkdir(parents=True,exist_ok=True)
sp.run(['sha256sum','-c',OUT/'rtl.sha256'],cwd=root,check=True)
words=assembler.assemble((here/'rx.ppe').read_text(),encoder=assembler.encode_v6,limit=256)
check=binascii.crc_hqx(b''.join(x.to_bytes(2,'big') for x in words),65535)
(d/'sensor.hpp').write_text('constexpr ppe::u16 code[]={'+','.join(map(str,words))+'};\nconstexpr ppe::Image sensor={code,'+str(len(words))+','+str(check)+'};\n')
cross='riscv64-unknown-elf-'
sp.run([cross+'g++','-march=rv32i','-mabi=ilp32','-Os','-fno-zero-initialized-in-bss','-ffreestanding','-nostdlib','-fno-exceptions','-fno-rtti','-msmall-data-limit=0','-Wall','-Wextra','-Werror','-DHARTS=1','-DLANES=4','-I',SDK,'-I',root/'runs/v8/sdk','-I',d,'-T',SDK/'rv.ld',SDK/'crt.S',here/'monitor.cpp','-o',d/'fw.elf'],check=True)
sp.run([cross+'objcopy','-O','binary',d/'fw.elf',d/'fw.bin'],check=True)
data=(d/'fw.bin').read_bytes()
assert len(data)<=3584
boot=data.ljust(4096,b'\xa5')
(d/'boot.bin').write_bytes(boot)
wire=b''.join(boot[i:i+4][::-1] for i in range(0,4096,4))
packet=[128|int(i,16) for i in wire.hex()]+[144|int(i,16) for i in f'{binascii.crc_hqx(wire,65535):04x}']
rev='3d3fb704b8adfc2e6d8c018763966e35a8060682'
for k in range(2):
    folder='codes-de-calcul-can'+('fd' if k else '')
    header='CAN'+('FD' if k else '')+'FrameGenerator.h'
    (d/(folder+'.h')).write_bytes((root/'vendor/can'/(folder+'.h')).read_bytes())
    sp.run(['g++','-std=c++17','-O2',f'-DFD={k}','-I',d,here/'ref.cpp','-o',d/f'ref{k}'],check=True)
rng=random.Random(1314)
def trial(fd,id,dlc,payload,kind='ok'):
    lines=sp.check_output([d/f'ref{fd}',str(id),str(dlc),*map(str,payload)],text=True).splitlines()
    frames=[line.split(' ',2) for line in lines]
    levels=bytearray()
    changed=False
    for b,dur,name in frames:
        val=int(b)
        if not changed and name==kind:
            val^=1
            changed=True
        levels.extend(bytes([255 if val else 251])*int(dur))
    assert kind=='ok' or changed,kind
    for _ in range(3):tick(0,0,255)
    for _ in range(4):tick(1,0,255)
    for b in packet:assert tick(1,b,255)&65535==0
    tick(1,64,255)
    first=None;prior=1;uart=None;reply=[]
    for t in range(1500000):
        raw=tick(1,0,levels[t-first] if first is not None and 0<=t-first<len(levels) else 255)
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
    digest=0
    for byte in payload:digest=(digest*33+byte)&255
    expected=[0,id>>8,id&255,len(payload),digest]
    ok=reply==expected if kind=='ok' else len(reply)==1 and reply[0] in range(1,7)
    assert st==0xc1 and ok and not raw&0xff00,(t,st,id,fd,kind,reply,expected)
    record=dict(fd=fd,id=id,dlc=dlc,payload=bytes(payload).hex(),fault=kind,bits=len(lines),clocks=t+1,reply=reply)
    print(fd,id,dlc,kind,reply,flush=True)
    return record
records=[]
for fd in [0,1]:
    for dlc,n in enumerate([0,1,2,3,4,5,6,7,8]+([12,16,20,24,32,48,64] if fd else [])):
        payload=[rng.randrange(256) for _ in range(n)]
        records.append(trial(fd,0 if not dlc else 2047 if dlc==1 else rng.randrange(2048),dlc,payload))
    for value in (0,255,85,170):
        records.append(trial(fd,0,15 if fd else 8,[value]*(64 if fd else 8)))
    for fault in ['S','CRC0','ACK SLOT*','EOF0']+(['FSB','P'] if fd else []):
        records.append(trial(fd,0,8,[0]*8,fault))
        records.append(trial(fd,0,8,[0]*8))
(here/'results.json').write_text(json.dumps(dict(seed=1314,reference=rev,fw_bytes=len(data),boot=sha(d/'boot.bin'),inputs={p.name:sha(p) for p in (here/'rx.ppe',here/'monitor.cpp',here/'ref.cpp',here/'run.py',OUT/'rtl.sha256')},cases=records),indent=2)+'\n')
