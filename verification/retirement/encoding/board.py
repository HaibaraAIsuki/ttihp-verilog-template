#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Reuse the 32-case physical fixture with controller stress images."""
from binascii import crc_hqx
import hashlib
import json
from pathlib import Path
import runpy
import struct

ROOT = Path(__file__).resolve().parents[3]
BENCH = ROOT/'verification/v10/board'
FENCES = (0x0000008f, 0xfff0808f, 0xffff8f8f, 0x0ff0000f, 0x8330000f, 0x0100000f)
REJECT = (0x0000100f, 0x0000208f, 0x000000f3, 0x00108073, 0xc00020f3,
          0x02001093, 0x00003083, 0x00003023, 0x000010e7, 0x020000b3)
WORDS = FENCES + REJECT


TARGETS = (0x1002, 0x1802, 0x4052, 0x4092, 0x17fe, 0x4006, 0xfffffffe)


def redirects():
    for target in TARGETS:
        rel = (target-4) & 0xffffffff
        jal = (0xef | ((rel>>20)&1)<<31 | ((rel>>1)&1023)<<21 |
               ((rel>>11)&1)<<20 | (rel & 0xff000))
        yield (0x05500093, jal, 0x00100073)
        hi = (target+2048)&0xfffff000
        yield (0x05500093, hi | 0x137, (target&4095)<<20 | 0x100e7, 0x00100073)
    # BEQ x1,x1,+4094 reaches 0x1002. BNE with identical sources falls through.
    for f in (0,1):
        yield (0x05500093, 0x7e108fe3 | f<<12, 0x00100073)


def pack(first, out, redirect=False):
    boot = runpy.run_path(str(BENCH/'images.py'))['boot']
    out.mkdir()
    payload = bytes.fromhex(''.join((first/'boot.hex').read_text().split()))
    checks = bytes.fromhex((first/'crc.hex').read_text())
    assert len(payload)==32*4096 and len(checks)==64
    base = json.loads((first/'images.json').read_bytes())
    records = []
    for i in range(16):
        rec = payload[4096*i:4096*(i+1)]+checks[2*i:2*i+2]
        assert hashlib.sha256(rec).hexdigest()==base[str(i)]
        records.append(rec)
    # Read back the sentinel through a dependent increment. An extra write,
    # including one to a different destination, changes the physical report.
    if redirect:
        for seq in redirects():
            records.append(boot(struct.pack('<'+'I'*len(seq),*seq)))
    else:
        for word in WORDS:
            assert ((word & 0x707f)==0x0f)==(word in FENCES)
            records.append(boot(struct.pack('<4I',0x05500093,word,0x00108093,0x00100073)))
    assert len(records)==32
    for i,b in enumerate(records):
        assert (crc_hqx(b,65535)!=0)==(i==13)
    (out/'boot.hex').write_text('\n'.join(''.join(b[:-2].hex() for b in records))+'\n')
    (out/'crc.hex').write_text('\n'.join(b[-2:].hex() for b in records)+'\n')
    ids = {i:hashlib.sha256(b).hexdigest() for i,b in enumerate(records)}
    (out/'images.json').write_text(json.dumps(ids,indent=1)+'\n')


def check(k,b,legacy):
    assert not legacy
    if k<16:
        return original(k,b,False)
    ok = WORDS[k-16] in FENCES
    expect = bytearray(128)
    expect[:7] = struct.pack('<IBBB',0x50453130,k,0x51,0xd0)
    expect[26:29] = (100000).to_bytes(3,'little')
    # 112..127 are first and last physical x1 writes, PC on terminal trap,
    # write count, halt seen, non-fetch data requests and other GPR writes.
    expect[112:] = struct.pack('<III4B',85,86 if ok else 85,12 if ok else 4,
                               2 if ok else 1,1,0,0)
    if redirect:
        pc = (TARGETS[(k-16)//2] if k<30 else (0x1002 if k==30 else 8))
        expect[112:] = struct.pack('<III4B',85,85,pc,1,1,0,int(k<30 and k%2))
    assert b==expect,(k,b.hex(),expect.hex())


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Enable assertions.')
    import sys
    redirect = sys.argv[1]=='redirect'
    if redirect:
        del sys.argv[1]
    if sys.argv[1]=='pack':
        pack(Path(sys.argv[2]),Path(sys.argv[3]),redirect)
    else:
        reports = runpy.run_path(str(BENCH/'reports.py'))
        original = reports['check']
        reports['records'].__globals__['check'] = check
        reports['main']()
