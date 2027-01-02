#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Generate the same channel workload under fixed and upgraded SPI schedules."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import runpy
import sys

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'programs/v10'))
from build import build
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def patterns(out,reference,mode,schedule):
    strong=mode=='strong'
    ref=mode in ('release','strong')
    assert not ref or reference
    out.mkdir(parents=True)
    chip=reference if ref else ROOT
    legacy=mode in ('release','compatible')
    same_edges=legacy or mode=='reprogrammed'
    boot='pair' if legacy or strong else 'fast'
    tag='pair' if ref else 'full'
    book=json.loads((ROOT/'evidence/v10/performance'/tag/'measurements.json').read_text())
    files=sorted((chip/'src').glob('*.v'))
    assert {p.name:sha(p) for p in files}==book['rtl']
    if strong:
        control = json.loads((ROOT/'evidence/v10/control/control.json').read_text())
        other, = (r for r in control['launch'] if r['label']=='dense' and r['unroll']==32)
        program = runpy.run_path(str(ROOT/'experiments/v10/control/build.py'))['build'](out/boot)
        # Align both dense-table runs at FIRE+183. Exclude boot and programming.
        warmup = other['launch']+183
        assert warmup==10927
    else:
        other=json.loads((ROOT/'evidence/v10/performance'/('pair' if legacy else 'full')/'measurements.json').read_text())
        program=build(out/boot,boot)
        warmup=10100
    symbols=(out/boot/('enh2.boot' if legacy or strong else 'enh4.boot')).read_bytes()
    assert program['boot_sha256']==other['boot_sha256']==hashlib.sha256(symbols).hexdigest()
    assert len(symbols)==8196
    table=[int(x,16)&255 for x in (ROOT/'programs/v10/rom.hex').read_text().split()]
    samples=[(0,0)]*6+[(1,0)]*6+[(1,v) for v in symbols]+[(1,64)]+[(1,0x249)]*warmup
    first=len(samples)
    if same_edges:
        timing=([(5,4,66)]*2+[(7,4,16)]*2 if schedule=='peak' else
                [(6,4,65)]*2+[(7,5,16)]*2)
    else:
        timing=[(5 if schedule=='peak' else 6,4,16)]*4
    limits=[128,128]+([128,128] if mode=='expanded' else [4,4])
    read=[]
    idle=[]
    for group in range(128):
        streams=[]
        for i,(low,high,start) in enumerate(timing):
            address=(31*group+3*i)%limits[i]
            sequence=[0]*(start+(group&1))
            frame=(0x30000|address)<<8
            for j in range(31,-1,-1):
                mosi=(frame>>j&1)<<2
                sequence.extend([mosi]*low)
                if j<8:
                    read.append((len(samples)+len(sequence),4+i,table[address]>>j&1))
                sequence.extend([mosi+2]*high)
            sequence.extend([0]*24+[1]*32)
            streams.append(sequence)
        for k in range(max(map(len,streams))):
            pins=sum((s[k] if k<len(s) else 1)<<(3*i) for i,s in enumerate(streams))
            samples.append((1,pins))
        idle.append(len(samples)-1)
    assert len(read)==4096 and len(idle)==128
    (out/'sequence.txt').write_text(''.join(f'{live} {pins&255:02x} {pins>>8:02x}\n' for live,pins in samples))
    with (out/'rtl.log').open('w') as f:
        subprocess.run(['iverilog','-g2012','-s','model','-DSIM','-DPPE_PORTABLE_RAM','-o','expected.vvp',
                       *files,ROOT/'verification/v10/monitor/golden.sv'],cwd=out,stdout=f,stderr=subprocess.STDOUT,check=True)
        subprocess.run(['vvp','-N','expected.vvp'],cwd=out,stdout=f,stderr=subprocess.STDOUT,check=True)
    values=[int(w,16) for w in (out/'levels.txt').read_text().split()]
    assert len(values)==len(samples) and values[8208]==0x510000
    assert all((values[j]&255)==0 for j in idle)
    for j,p,b in read:
        assert (values[j]>>p)&1 and ((values[j]>>(p+8))&1)==b,(j,p,b)
    with (out/'vectors.hex').open('w') as f:
        for (live,pins),word in zip(samples,values,strict=True):
            print(f'{live}{pins&255:02x}{pins>>8:02x}{word:06x}',file=f)
    releases=sum((v&~w&(v>>8)&(w>>8)&255).bit_count() for v,w in zip(values,values[1:]))
    assert releases==(0 if ref else 256)
    meta=dict(mode=mode,profile=schedule,timing=timing,addresses=limits,groups=128,bytes=len(read)//8,
              samples=len(samples),first=first,active_cycles=len(samples)-first,
              releases=releases,input=sha(out/'sequence.txt'),vectors=sha(out/'vectors.hex'),
              payload=hashlib.sha256(bytes(b for j,p,b in read)).hexdigest(),boot=other['boot_sha256'])
    (out/'workload.json').write_text(json.dumps(meta,indent=2)+'\n')
    print('PASS workload',mode,schedule,len(samples),meta['active_cycles'],meta['bytes'],flush=True)


if __name__=='__main__':
    if not __debug__:
        sys.exit('Enable assertions.')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('out',type=Path)
    p.add_argument('mode',choices=['release','strong','compatible','reprogrammed','matched','expanded'])
    p.add_argument('profile',choices=['peak','reserve'])
    p.add_argument('--reference',type=Path)
    a=p.parse_args()
    patterns(a.out.resolve(),a.reference.resolve() if a.reference else None,a.mode,a.profile)
