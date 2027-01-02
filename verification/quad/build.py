#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Construct a joint SPI miter from the four-engine command and pad paths."""
import argparse
from pathlib import Path
import sys
import hashlib
import json
import shutil

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path.insert(0,str(ROOT/'programs/v10'))
from build import image, crc


def make(out,low,stagger,corrupt,early):
    out.mkdir(parents=True)
    words,window=image(True)
    ref=[int(v,16)&255 for v in (ROOT/'programs/v10/rom.hex').read_text().split()]
    assert len(words)==256 and len(ref)==128
    routes=[(j//4)*3+j%4 if j%4<3 else 0 for j in range(16)]
    for j in range(4):
        routes[12+j]|=256+((j*4+3)<<4)
    for name,arr in [('words',words),('routes',routes),('reply',ref)]:
        (out/(name+'.hex')).write_text(''.join(f'{n:x}\n' for n in arr))
    src=ROOT/'src'
    owned=(src/'owned.v').read_text()
    def part(start,end):
        assert owned.count(start)==owned.count(end)==1 and owned.index(start)<owned.index(end)
        return owned[owned.index(start):owned.index(end)]
    core=part(' wire [7:0] active,done,fault',' wire [31:0] ram,buf0,buf1;')
    tail=part('module ppe_mailboxes','module bank #')
    leads=[31,35,39,34] if stagger else [16]*4
    guard='i==0 ? 31 : i==1 ? 35 : i==2 ? 39 : 34' if stagger else '16'
    gap=max(leads)+32*(low+4)+20
    body=(HERE/'quad.sv').read_text()
    for token,value in dict(CRC=f'{crc(words):04x}',WINDOW=f'{window:04x}',SOC=core,OTHER=tail,LOW=low,
            LEAD=guard,EARLY=int(early or low==6),BOUND=gap,
            CORRUPT='i==3 && b==7' if corrupt else "1'b0").items():
        assert body.count('@'+token+'@')==1
        body=body.replace('@'+token+'@',str(value))
    (out/'quad.sv').write_text(body)
    files=['ppe_sample_filter.v','ppe_engine.v','router.v','mac.v','stream.v']
    for f in files:
        shutil.copyfile(src/f,out/f)
    finish=24+1024+16+1+32+gap
    (out/'model.ys').write_text(f"""read_verilog -sv -D PPE_PORTABLE_RAM {' '.join(files)}
read_verilog -formal -sv quad.sv
hierarchy -check -top quad
proc
flatten
opt -full
memory -nomap -nordff
opt_clean
clk2fflogic
opt -full
chformal -lower
check -assert
write_btor -s quad.btor
""")
    inputs=[*(src/f for f in files),src/'owned.v',HERE/'quad.sv',HERE/'build.py',
            ROOT/'programs/v10/rom.hex',ROOT/'programs/v10/spi_fast.ppe',ROOT/'programs/v10/build.py',ROOT/'sdk/assembler.py']
    def digest(p):
        return hashlib.sha256(p.read_bytes()).hexdigest()
    d=dict(low=low,high=4,leads=leads,early=int(early or low==6),flip=corrupt,
           finish=finish,half_step=2*finish,source={str(p.relative_to(ROOT)):digest(p) for p in inputs},
           fixture={p.name:digest(p) for p in sorted(out.iterdir())})
    (out/'setup.json').write_text(json.dumps(d,indent=2)+'\n')


if __name__=='__main__':
    if not __debug__:
        sys.exit('Enable assertions')
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('out',type=Path)
    a.add_argument('low',type=int,choices=[5,6])
    a.add_argument('--stagger',action='store_true')
    a.add_argument('--corrupt',action='store_true')
    a.add_argument('--early',action='store_true')
    args=a.parse_args()
    make(args.out,args.low,args.stagger,args.corrupt,args.early)
