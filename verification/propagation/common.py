#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Generate identical 2+2 firmware and pin stimuli for two RTL revisions."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

if not __debug__:
    raise SystemExit('Enable assertions')
ROOT=Path(__file__).resolve().parents[2]
OUT=Path(sys.argv[1]).resolve()
OUT.mkdir(parents=True)
program=ROOT/'programs/v10'
sys.path.insert(0,str(program))
from build import build

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

table=[int(x,16)&255 for x in (program/'rom.hex').read_text().split()]
image=build(OUT/'pair','pair')
assert image['host_bytes']==2312
wire=(OUT/'pair/enh2.boot').read_bytes()
assert len(wire)==8196
reference=json.loads((ROOT/'evidence/v10/performance/pair/measurements.json').read_text())
assert reference['boot_sha256']==image['boot_sha256']

# For each schedule, every address occurs on both table lanes. The ordinary
# lanes exercise all four defined addresses. Frame lengths and gap differ
# from the throughput fixture. Compare all pin states throughout each frame.
idle=0x249
samples=[(0,0)]*6+[(1,0)]*6+[(1,v) for v in wire]+[(1,64)]+[(1,idle)]*9350
expect=[]
quiet=[]
counts=[set() for i in range(4)]
profiles=[
    [(5,4,66)]*2+[(7,4,16)]*2,
    [(6,4,65)]*2+[(7,5,16)]*2,
]
for spec in profiles:
    for r in range(128):
        streams=[]
        at=len(samples)
        for i,(lo,hi,lead) in enumerate(spec):
            address=(31*r+3*i)%(128 if i<2 else 4)
            counts[i].add(address)
            seq=[0]*(lead+(r&1))
            for b in reversed(range(24)):
                payload=(((0x30000|address)>>b)&1)<<2
                seq.extend([payload]*lo+[payload+2]*hi)
            for b in reversed(range(8)):
                seq.extend([0]*lo)
                expect.append((at+len(seq),i+4,(table[address]>>b)&1))
                seq.extend([2]*hi)
            seq.extend([0]*24+[1]*32)
            streams.append(seq)
        length=max(map(len,streams))
        for k in range(length):
            pins=sum((seq[k] if k<len(seq) else 1)<<(3*i) for i,seq in enumerate(streams))
            samples.append((1,pins))
        quiet.append(len(samples)-1)
assert list(map(len,counts))==[128,128,4,4]
assert len(expect)==8192 and len(quiet)==256
raw=''.join(f'{live} {pins&255:02x} {pins>>8:02x}\n' for live,pins in samples)
meta=dict(samples=len(samples),boot=image['boot_sha256'],bits=len(expect),groups=len(quiet),
          input=hashlib.sha256(raw.encode()).hexdigest(),schedules=profiles)
views={}
for label,root in [('release',Path(sys.argv[2]).resolve()),('v10',ROOT)]:
    out=OUT/label
    out.mkdir()
    rtl=sorted((root/'src').glob('*.v'))
    hashes={p.name:sha(p) for p in rtl}
    if label=='release':
        assert hashes==reference['rtl']
    (out/'sequence.txt').write_text(raw)
    subprocess.run(['iverilog','-g2012','-s','model','-DSIM','-DPPE_PORTABLE_RAM',
                    '-o','golden.vvp',*rtl,ROOT/'verification/v10/monitor/golden.sv'],cwd=out,check=True)
    subprocess.run(['vvp','-N','golden.vvp'],cwd=out,check=True)
    words=(out/'levels.txt').read_text().splitlines()
    assert len(words)==len(samples)
    values=[int(w,16) for w in words]
    assert values[8208]==0x510000
    assert all((values[j]&255)==0 for j in quiet)
    for j,pin,bit in expect:
        val=values[j]
        assert (val>>pin)&1 and ((val>>(pin+8))&1)==bit,(j,pin,bit,words[j])
    with (out/'vectors.hex').open('w') as f:
        for (live,pins),val in zip(samples,values,strict=True):
            print(f'{live}{pins&255:02x}{pins>>8:02x}{val:06x}',file=f)
    views[label]=values
    meta[label]=dict(rtl=hashes,vectors=sha(out/'vectors.hex'))
a,b=views.values()
deltas=0
for i,(left,right) in enumerate(zip(a,b,strict=True)):
    diff=left^right
    if not diff:
        continue
    # Status and enable must agree. Every difference on the unmasked
    # interface must be the extra high data sample on a disabled pin.
    assert not diff&0xff00ff and left&diff==0
    pins=diff>>8
    assert not (pins&left) and i and (a[i-1]&pins)==pins
    assert ((a[i-1]>>8)&pins)==pins
    deltas+=pins.bit_count()
assert deltas>0
meta['released_high_pin_differences']=deltas
(OUT/'summary.json').write_text(json.dumps(meta,indent=2)+'\n')
print('PASS common',len(samples),'cycles,',len(expect),'reply bits,',deltas,'disabled pin differences')
