#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Pack the same full boot images used by the public-pin witnesses."""
from binascii import crc_hqx
import hashlib
import json
from pathlib import Path
import subprocess
import sys


def boot(binary):
    raw=binary.ljust(4096,b'\xa5')
    assert len(raw)==4096
    data=b''.join(raw[i:i+4][::-1] for i in range(0,4096,4))
    return data+crc_hqx(data,65535).to_bytes(2,'big')


def unpack(blob):
    assert len(blob)==8196
    assert all(x>>4==(8 if i<8192 else 9) for i,x in enumerate(blob))
    data=bytes((blob[i]&15)*16+(blob[i+1]&15) for i in range(0,len(blob),2))
    assert crc_hqx(data,65535)==0
    return data


def read(path):
    return [int(x,16) for x in path.read_text().split()]


def pack(edges,out):
    here=Path(__file__).resolve().parent
    out.mkdir()
    data={i:unpack(read(edges/name/'boot.hex')) for i,name in enumerate(['table','mail','pad'])}
    a=read(edges/'align/demo.hex')
    assert len(a)==4*8196
    for n,i in enumerate((3,12,6,7)):
        data[i]=unpack(a[n*8196:(n+1)*8196])
    for i in [4,5,8,9,10,11]:
        elf=out/str(i)
        binary=elf.with_suffix('.bin')
        subprocess.run(['riscv64-unknown-elf-gcc','-nostdlib','-march=rv32i','-mabi=ilp32',
                        '-Wl,-Ttext=0','-DCASE='+str(i),here/'access.S','-o',elf],check=True)
        subprocess.run(['riscv64-unknown-elf-objcopy','-O','binary',elf,binary],check=True)
        data[i]=boot(binary.read_bytes())
    data[13]=data[3][:-1]+bytes([data[3][-1]^1])
    data[14]=data[0]
    data[15]=data[3]
    # Start at PC 0 with ADDI x1,x0,85 and execute the case at PC 4.
    # PC 8 and PC 12 each contain EBREAK to stop the aligned controls.
    links=[
        0x002000ef,  # JAL x1, +2
        0x006000e7,  # JALR x1, 6(x0)
        0x007000e7,  # JALR x1, 7(x0) clears bit zero
        0xfffff0ef,  # JAL x1, -2
        0x008000ef,  # JAL x1, +8
        0x00d000e7,  # JALR x1, 13(x0)
        0x0020006f,  # JAL x0, +2
        0x00600067,  # JALR x0, 6(x0)
    ]
    for funct,rs1,rs2 in [(0,1,1),(1,1,0),(4,0,1),(5,1,0),(6,0,1),(7,1,0),
                           (0,1,0)]:  # BEQ x1,x0,+2 is not taken
        links.append(0x163 | funct<<12 | rs1<<15 | rs2<<20)
    links.append(0xfb1080e7)  # JALR x1, -79(x1) with a source/destination alias
    assert len(links)==16
    for i,word in enumerate(links,16):
        payload=[0x05500093,word,0x00100073,0x00100073]
        data[i]=boot(b''.join(w.to_bytes(4,'little') for w in payload))
    bodies=[]
    heads=[]
    meta={}
    for i in range(32):
        payload=data[i]
        assert len(payload)==4098 and (crc_hqx(payload,65535)!=0)==(i==13)
        bodies.append(payload[:-2].hex())
        heads.append(payload[-2:].hex())
        meta[i]=hashlib.sha256(payload).hexdigest()
    (out/'boot.hex').write_text('\n'.join(''.join(bodies))+'\n')
    (out/'crc.hex').write_text('\n'.join(heads)+'\n')
    (out/'images.json').write_text(json.dumps(meta,indent=1)+'\n')
    print('PASS packed 32 tests, including corrupted CRC and deselections')


if __name__=='__main__':
    pack(*(Path(s) for s in sys.argv[1:]))
