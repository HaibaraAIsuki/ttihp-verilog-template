"""Read-only digital clients. The simulation bridge performs no protocol processing."""
from pathlib import Path
import sys, random, subprocess as sp, json, binascii, hashlib
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
sys.path.insert(0,str(ROOT))
from tools import assembler
from tools.programs import delays
from reference import plan, wave, validate

SDK=ROOT/'experiments/v8/sdk'
LAB=ROOT/'runs/v8plus/process'
LIB=ROOT/'runs/v8plus/protocols/cplus'
SEED=0x22C017

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def source(role):
    p=1302 if role==17 else 41667
    l=['DRIVE 1,1,1','DELAY 100']
    if role==17:
        l += ['DRIVE 1,0,1','DELAY 3999','DRIVE 1,1,1',delays(25000+32*p-4)]
    l += ['TXGET FOREVER','CALL tx']*(2 if role==17 else 10)
    l += ['DELAY 3','DRIVE 1,1,0']
    if role==17:
        l += ['DELAY 1100','EXPECT 1,1','COUNT 194','poll:','BRPIN 1,0,start','DELAY 60','LOOP poll','END']
    l += ['idle:','BRPIN 1,1,idle','start:',delays(p//2-1),'EXPECT 1,0',
          'COUNT 8','rx:',delays(p-2),'SAMPLE 1,LSB','LOOP rx','RXPUT 1',delays(p-3),
          'SAMPLE 1,LSB',delays(p-1),'EXPECT 1,1','RXPUT 1','JUMP idle']
    l += ['tx:','COUNT 7','DRIVE 1,0,1',delays(p-1),'data:',
          'TXBIT 0,LSB',delays(p-2),'LOOP data','TXBIT 0,LSB',delays(p-2),'TXGET 512',
          'TXBIT 0,LSB',delays(p-1),'DRIVE 1,1,1',delays(p-5),'RET']
    return '\n'.join(l)+'\n'


def encoded(label,src):
    words=assembler.assemble(src,encoder=assembler.encode_v6,limit=256)
    crc=binascii.crc_hqx(b''.join(i.to_bytes(2,'big') for i in words),65535)
    return (f'static constexpr u16 {label}_words[]={{'+','.join(map(str,words))+'};\n'
            f'static constexpr Image {label}={{{label}_words,{len(words)},{crc}}};\n')


def build(d,role,address):
    d.mkdir(parents=True,exist_ok=True)
    src=source(role)
    (d/'serial.ppe').write_text(src)
    h=f'static constexpr unsigned role={role},address={address};\n\n'
    h+=encoded('program',src)+encoded('diagnostic',(ROOT/'programs/uart_tx.ppe').read_text())
    (d/'config.hpp').write_text(h)
    sp.run(['riscv64-unknown-elf-g++','-march=rv32i','-mabi=ilp32','-Os','-ffreestanding','-nostdlib',
            '-fno-exceptions','-fno-rtti','-fno-threadsafe-statics','-msmall-data-limit=0','-fno-use-cxa-atexit',
            '-Wall','-Wextra','-Werror','-DHARTS=1','-DLANES=4','-I',SDK,'-I',d,'-T',SDK/'rv.ld',
            SDK/'crt.S',HERE/'client.cpp','-o',d/'firmware.elf'],check=True,cwd=d)
    sp.run(['riscv64-unknown-elf-objcopy','-O','binary',d/'firmware.elf',d/'firmware.bin'],check=True)
    data=(d/'firmware.bin').read_bytes()
    assert len(data)<=3584
    blob=data.ljust(4096,b'\xa5')
    (d/'boot.bin').write_bytes(blob)
    wire=b''.join(blob[i:i+4][::-1] for i in range(0,4096,4))
    packet=wire+binascii.crc_hqx(wire,65535).to_bytes(2,'big')
    controls=bytes((128 if i<4096 else 144)|v for i,b in enumerate(packet) for v in (b>>4,b&15))
    (d/'commands.bin').write_bytes(controls)
    return len(assembler.assemble(src,encoder=assembler.encode_v6,limit=256))

def run(role):
    exe=LAB/f'runner{role}'
    sp.run(['g++','-std=c++17','-O2',HERE/'runner.cpp',LIB/'cplus.so','-o',exe],check=True)
    records=[]
    for i,(address,group) in enumerate(plan(role,random.Random(SEED+role))):
        d=LAB/f'{role}-{i}'
        words=build(d,role,address)
        row=dict(address=address,words=words,
                 hashes={f:sha(d/f) for f in ('serial.ppe','config.hpp','boot.bin','commands.bin')},trials=[])
        for j,case in enumerate(group):
            peer=d/f'peer{j}.txt'
            trace=d/f'trace{j}.txt'
            peer.write_text(wave(role,case))
            sp.run([exe,d/'commands.bin',peer,trace],cwd=d,check=True)
            result=validate(role,case,trace)
            print(role,i,case['kind'],result,flush=True)
            row['trials'].append(dict(kind=case['kind'],stimulus=sha(peer),trace=sha(trace),**result))
        records.append(row)
    (LAB/f'{role}.json').write_text(json.dumps(records,indent=2)+'\n')

if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    LAB.mkdir(parents=True,exist_ok=True)
    sp.run(['sha256sum','-c',LIB/'rtl.sha256'],cwd=ROOT,check=True)
    for role in map(int,sys.argv[1:] or [17,22]):run(role)
