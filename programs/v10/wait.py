#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Build the optional V10 wait image without changing the FPGA stress control."""
import argparse
import binascii
import hashlib
import json
from pathlib import Path
import runpy
import subprocess
import tempfile

HERE=Path(__file__).resolve().parent
CC='riscv64-unknown-elf-'
PC=0x69c
BASE='33a0add32c9de7eeb1d9cae4aa661bc827f5403bc2b9ce68568db5f240ff3328'
BOOT='b40157885260a7c782efddb933e53366f3af9f5760f6853e55814a86f81d5d60'
HOST='173118118127afeabdb345c98b00d8c3033b40a780f9d92932038f9daeda68cc'


def digest(data):
    return hashlib.sha256(data).hexdigest()


def make(dest):
    dest.mkdir(parents=True)
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        fast=runpy.run_path(str(HERE/'build.py'))['build'](root,'fast')
        if fast['boot_sha256']!=BASE:
            raise ValueError('Unrecognized compiler output. Refusing to change the loop at a fixed address.')
        def run(tool,*args):
            subprocess.run([CC+tool,*args],cwd=root,check=True)
        run('gcc','-march=rv32i','-mabi=ilp32','-nostdlib','-Wl,-e,spin,--no-relax,-Ttext=0',
            HERE/'wait.S','-o','spin.elf')
        run('objcopy','-O','binary','--only-section=.text','spin.elf','spin.bin')
        run('objcopy','-O','binary','--only-section=.text','host.elf','text.bin')
        original=(root/'host.bin').read_bytes()
        text=(root/'text.bin').read_bytes()
        code=(root/'spin.bin').read_bytes()
        assert len(code)==36 and len(text)==0x6d0 and original.startswith(text)
        assert text[PC-4:PC]==bytes.fromhex('23a6e702')
        (root/'new.bin').write_bytes(text[:PC]+code+text[PC+len(code):])
        run('objcopy','--update-section','.text=new.bin','host.elf',dest/'host.elf')
        run('objcopy','-O','binary',dest/'host.elf',dest/'host.bin')
        data=(dest/'host.bin').read_bytes()
        assert data==original[:PC]+code+original[PC+len(code):] and digest(data)==HOST
        (dest/'private.hex').write_bytes((root/'private.hex').read_bytes())
    payload=data.ljust(4096,b'\xa5')
    packed=b''.join(payload[j:j+4][::-1] for j in range(0,4096,4))
    crc=binascii.crc_hqx(packed,65535)
    wire=bytes(0x80+int(x,16) for x in packed.hex())+bytes(0x90+int(x,16) for x in f'{crc:04x}')
    assert len(wire)==8196 and digest(wire)==BOOT
    (dest/'enh4.boot').write_bytes(wire)
    record=dict(fast,boot_sha256=BOOT,host_crc=f'{crc:04x}',host_sha256=HOST,
                stress_boot_sha256=BASE,wait_pc=PC,shift_count=8)
    (dest/'image.json').write_text(json.dumps(record,indent=2)+'\n')
    return record


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Enable assertions.')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('output',type=Path)
    print(make(p.parse_args().output.resolve()))
