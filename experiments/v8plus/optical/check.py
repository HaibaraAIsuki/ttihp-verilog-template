"""Run a frozen C+ top with independent forward and return paths."""
from images import HERE, ROOT, build_image
import subprocess as sp
from pathlib import Path
import json,random,binascii,hashlib,sys
from reference import cases, validate

LAB=ROOT/'runs/v8plus/optical'
SDK=ROOT/'experiments/v8/sdk'
LIB=ROOT/'runs/v8plus/protocols/cplus'
SEED=0x28C027

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def build(d,role,addr,value,flip):
    d.mkdir(parents=True,exist_ok=True)
    size=build_image(d,role,addr,value,flip)
    sp.run(['riscv64-unknown-elf-g++','-march=rv32i','-mabi=ilp32','-Os','-ffreestanding','-nostdlib',
            '-fno-exceptions','-fno-rtti','-fno-threadsafe-statics','-msmall-data-limit=0','-fno-use-cxa-atexit',
            '-Wall','-Wextra','-Werror','-DHARTS=1','-DLANES=4','-I',SDK,'-I',d,'-T',SDK/'rv.ld',
            SDK/'crt.S',HERE/'client.cpp','-o',d/'firmware.elf'],check=True,cwd=d)
    sp.run(['riscv64-unknown-elf-objcopy','-O','binary',d/'firmware.elf',d/'firmware.bin'],check=True)
    data=(d/'firmware.bin').read_bytes()
    assert len(data)<=3584
    boot=data.ljust(4096,b'\xa5')
    (d/'boot.bin').write_bytes(boot)
    wire=b''.join(boot[i:i+4][::-1] for i in range(0,4096,4))
    packet=wire+binascii.crc_hqx(wire,65535).to_bytes(2,'big')
    (d/'commands.bin').write_bytes(bytes((128 if i<4096 else 144)|v for i,b in enumerate(packet) for v in (b>>4,b&15)))
    return size


def run(role):
    exe=LAB/f'runner{role}'
    sp.run(['g++','-std=c++17','-O2',HERE/'runner.cpp',LIB/'cplus.so','-o',exe],check=True)
    records=[]
    for i,(addr,value,flip,group) in enumerate(cases(role,random.Random(SEED+role))):
        d=LAB/f'{role}-{i}'
        words=build(d,role,addr,value,flip)
        row=dict(addr=addr,value=value,flip=flip,words=words,
                 hashes={f:sha(d/f) for f in ('wave.ppe','config.hpp','boot.bin','commands.bin')},trials=[])
        for j,(name,stim,expect) in enumerate(group):
            peer=d/f'peer{j}.txt'
            trace=d/f'trace{j}.txt'
            peer.write_text(str(int(role==20))+'\n'+''.join(f'{duration} {int(level)}\n' for duration,level in stim))
            sp.run([exe,d/'commands.bin',peer,trace],cwd=d,check=True)
            edges=[tuple(map(int,r.split())) for r in trace.read_text().splitlines()]
            got,detail=validate(role,edges,addr,value,flip)
            print(role,i,name,edges[-1][0],got.hex(),detail,flush=True)
            assert got==expect,(role,i,name,expect.hex(),got.hex())
            assert edges[-1][1]>>16==(0xe0 if got[0] else 0xc1)
            row['trials'].append(dict(kind=name,clocks=edges[-1][0],result=got.hex(),
                stimulus=sha(peer),trace=sha(trace),measurement=detail))
        records.append(row)
    (LAB/f'{role}.json').write_text(json.dumps(records,indent=2)+'\n')


if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    LAB.mkdir(parents=True,exist_ok=True)
    sp.run(['sha256sum','-c',LIB/'rtl.sha256'],cwd=ROOT,check=True)
    for role in map(int,sys.argv[1:] or [20,27,28]):run(role)
