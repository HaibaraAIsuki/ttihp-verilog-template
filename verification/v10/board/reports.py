#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check the complete four-page digital report, including expected release differences."""
import argparse
import hashlib
import json
from pathlib import Path
import random
import re


def check(case,b,legacy):
    def le(i,count=2):
        return int.from_bytes(b[i:i+count],'little')
    assert len(b)==128 and le(0,4)==0x50453130 and b[4]==case
    assert b[5]==(0x61 if case==13 else 0 if case==15 else 0x51)
    assert b[7]==0 and le(23,3)==0 and not any(b[29:32])
    assert le(16)==b[9] and not any(b[80:96]) and (case>=16 or not any(b[112:]))
    if case!=14:
        assert le(26,3)==(0 if case in (13,15) else 100000)
    assert le(20,3)=={14:0xc40101,15:0x010000}.get(case,0)
    if case>=16:
        link=case in (20,21) or (legacy and case in (16,17,18,19,31))
        pc={19:2,20:12,21:12,30:8}.get(case,6)
        assert le(112,4)==85 and le(116,4)==(8 if link else 85)
        assert le(120,4)==pc and b[124:]==bytes([1+int(link),1,0,0])
    if case==0:
        # Old firmware exits at the first unsupported B601 selection on PPE2.
        widths=[3,6,3]*2 if legacy else [3]*12
        assert b[8]==len(widths) and b[9]==sum(widths)
        for j,w in enumerate(widths):
            drive=1<<(j//3)
            assert b[32+j*4:36+j*4]==bytes([w,drive,drive,0xc8])
    elif case==2:
        assert b[8:10]==bytes([8,8])
        for j in range(8):
            drive=1<<(j%4)
            data=0 if j>=4 and legacy else drive
            assert b[32+j*4:36+j*4]==bytes([1,drive,data,0 if j>=4 else 0xc4])
    else:
        assert b[8]==0 and b[9]==int(case==14)
    assert not any(b[32+4*b[8]:96])
    if case==1:
        # Bit 4=fault, 3=writer present, 2=valid, 1=fresh, 0=SNAP.
        # The V10 client requires a hidden failed writer before testing END.
        observed=[le(96+j*4,4) for j in range(4)]
        expected=([0xfe1fac53,0xfe110000,0,0] if legacy else
                  [0xfe110000,0xfe110000,0xfe0fac53,0xfe0fac53])
        assert observed==expected
    else:
        assert not any(b[96:112])
    # Wide flags, strobe of first non-program access, reads, writes, first/last address.
    actual=(*b[10:14],le(14),le(18))
    expected={3:(3,15,1,3,0x4014,0x4004),10:(0,15,1,2,0x1004,0x4004),
              11:(0,2,1,2,0x1000,0x4004),12:(0,0,2,3,0x4040,0x4004)}
    if legacy:
        expected.update({4:(0,3,0,1,0x1000,0x1000),5:(0,15,0,1,0x1000,0x1000),
                         6:(3,15,0,1,0x4014,0x4014),7:(0,15,0,1,0x4004,0x4004),
                         8:(0,0,1,0,0x1000,0x1000),9:(0,0,1,0,0x1000,0x1000)})
    assert actual==expected.get(case,(0,0,0,0,0,0)),(case,actual)
    status={**{i:0xd0 for i in range(4,10)},12:0xe1,13:0,14:0xc4,15:0}
    status.update({j:0xd0 for j in range(16,32)})
    if legacy:
        status.update({0:0xe8,1:0,7:0xd1})
    assert b[6]==status.get(case,0xc1)
    if case==14:
        assert 0<le(26,3)<100000


def plan():
    rng=random.Random(100403)
    series=[]
    for _ in range(8):
        group=list(range(32))
        rng.shuffle(group)
        series+=group
    return series


def records(path,legacy):
    results=[]
    for s in path.read_text().splitlines():
        if not s.startswith('DATA '):
            continue
        hit=re.fullmatch(r'DATA ([0-2]\d|3[01]) ([0-9a-f]{256})',s)
        assert hit,s[:60]
        k=int(hit[1])
        b=bytes.fromhex(hit[2])
        check(k,b,legacy)
        results.append((k,b))
    assert results
    return results


def main():
    assert __debug__
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('revision',choices=['reference','edge'])
    p.add_argument('sim',type=Path)
    p.add_argument('--smoke',type=Path)
    p.add_argument('--series',type=Path)
    p.add_argument('--out',type=Path,required=True)
    args=p.parse_args()
    old=args.revision=='reference'
    sim=records(args.sim,old)
    assert [k for k,b in sim]==list(range(32))
    assert 'SIM PASS' in args.sim.read_text().splitlines()
    assert not args.series or args.smoke
    out=dict(revision=args.revision,bytes_per_case=128,sim=[b.hex() for k,b in sim])
    for tag,order in [('smoke',list(range(32))),('series',plan())]:
        path=getattr(args,tag)
        if not path:
            continue
        actual=records(path,old)
        assert len(actual)==len(order)
        for j,(row,idx) in enumerate(zip(actual,order)):
            assert row==sim[idx],(tag,j,idx,row[1].hex(),sim[idx][1].hex())
        assert f'PASS {len(order)} complete hardware measurements, double report readback and disarm' in path.read_text().splitlines()
        raw=b''.join(b for _,b in actual)
        out[tag]=dict(cases=len(actual),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
    args.out.write_text(json.dumps(out,indent=1)+'\n')
    counts=[out[x]['cases'] for x in ('smoke','series') if x in out]
    print('PASS',args.revision,'32 simulation reports,',sum(counts),'matching FPGA reports')


if __name__=='__main__':
    main()
