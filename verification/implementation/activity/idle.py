#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Build an optional post-FIRE wait loop, preserving the stress firmware separately."""
import argparse
import binascii
import hashlib
import json
from pathlib import Path
import struct
import subprocess

ROOT = Path(__file__).resolve().parents[3]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def jump(offset):
    assert -2048 <= offset <= 0 and offset%4==0
    bits = offset & 0x1fffff
    return ((bits>>20)<<31 | (bits & 0x7fe)<<20 | (bits & 0x800)<<9 |
            bits & 0xff000 | 0x6f)


def prepare(source, dest, count):
    assert count in (0,1,8)
    dest.mkdir(parents=True)
    w = json.loads((source/'workload.json').read_text())
    assert w['mode'] in ('strong','matched','expanded')
    ref = w['mode']=='strong'
    raw = source/('pair' if ref else 'fast')/'host.bin'
    wire = source/('pair/enh2.boot' if ref else 'fast/enh4.boot')
    assert sha(wire)==w['boot']
    pc = 0x56c if ref else 0x69c
    data=raw.read_bytes()
    assert len(data)==(3316 if ref else 2800)
    # Validate the successful path: load 1, set MMIO base, FIRE, then
    # the scratch-RAM read/write loop, ending in the original back edge.
    assert struct.unpack_from('<4I',data,pc-12)==(0x00100713,0x000047b7,0x02e7a623,0x00001737)
    assert struct.unpack_from('<I',data,pc+32)==(jump(-28),)
    # SLLI x0, x0, 31 is an integer shift with no register side effect.
    # JAL x0, -4*count always returns to the first instruction.
    code=struct.pack('<'+'I'*(1+count),*[0x01f01013]*count,jump(-4*count))
    alt=data[:pc]+code+data[pc+len(code):]
    assert len(alt)==len(data) and alt[:pc]==data[:pc] and alt[pc+36:]==data[pc+36:]
    (dest/'wait.bin').write_bytes(alt)
    def encode(program):
        padded=program.ljust(4096,b'\xa5')
        packed=b''.join(padded[i:i+4][::-1] for i in range(0,4096,4))
        crc=binascii.crc_hqx(packed,65535)
        return bytes([128+int(c,16) for c in packed.hex()]+[144+int(c,16) for c in f'{crc:04x}'])
    original=wire.read_bytes()
    assert encode(data)==original
    symbols=encode(alt)
    (dest/'wait.boot').write_bytes(symbols)
    lines=(source/'sequence.txt').read_text().splitlines()
    assert len(lines)==w['samples'] and sha(source/'sequence.txt')==w['input']
    for i,b in enumerate(symbols,12):
        assert lines[i]==f'1 {original[i-12]:02x} 00'
        lines[i]=f'1 {b:02x} 00'
    (dest/'sequence.txt').write_text('\n'.join(lines)+'\n')
    with (dest/'rtl.log').open('w') as f:
        subprocess.run(['vvp','-N',source/'expected.vvp'],cwd=dest,stdout=f,stderr=subprocess.STDOUT,check=True)
    assert (dest/'levels.txt').read_bytes()==(source/'levels.txt').read_bytes()
    values=(dest/'levels.txt').read_text().split()
    assert len(values)==w['samples']
    with (dest/'vectors.hex').open('w') as f:
        for line,value in zip(lines,values,strict=True):
            print(line.replace(' ','')+value,file=f)
    assert sha(source/'vectors.hex')==w['vectors']
    assert (source/'vectors.hex').read_text().splitlines()[8208:]==(dest/'vectors.hex').read_text().splitlines()[8208:]
    meta=dict(w,base_boot=w['boot'],base_trace=w['vectors'],post_fire_pc=pc,
              shift_count=count,image=sha(dest/'wait.bin'),boot=sha(dest/'wait.boot'),
              input=sha(dest/'sequence.txt'),vectors=sha(dest/'vectors.hex'))
    (dest/'workload.json').write_text(json.dumps(meta,indent=2)+'\n')
    print('PASS',w['mode'],w['profile'],count,len(values),'unchanged output samples')


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Enable assertions.')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('shifts',type=int,choices=(0,1,8))
    args=p.parse_args()
    prepare(args.source.resolve(),args.out.resolve(),args.shifts)
