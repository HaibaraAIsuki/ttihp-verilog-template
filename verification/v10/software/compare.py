#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Compare loader schedules and CPU variants without editing production modules."""
import argparse
import csv
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
SOURCE=ROOT/'programs/v10'
OPTIONS={
    'selected':[],
    'alu':['TWO_CYCLE_ALU'],
    'compare':['TWO_CYCLE_COMPARE'],
    'both':['TWO_CYCLE_ALU','TWO_CYCLE_COMPARE'],
    'barrel':['BARREL_SHIFTER'],
}
NAMES='launch requests instruction other mmio cycles active_requests scratch'.split()


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def variant(name,parameters,directory,src):
    folder=directory/name
    folder.mkdir()
    text=(src/'owned.v').read_text()
    a='if(i<CPUS) begin\n'
    b='.ENABLE_COUNTERS64(0)) cpu('
    assert text.count(a)==text.count(b)==1
    # Name the otherwise implicit generate block for the passive mem_instr tap.
    text=text.replace(a,'if(i<CPUS) begin: observe_cpu\n')
    extra=''.join(',.'+p+'(1)' for p in parameters)
    (folder/'observation.v').write_text(text.replace(b,'.ENABLE_COUNTERS64(0)'+extra+') cpu('))
    files=[f for f in sorted(src.glob('*.v')) if f.name!='owned.v']
    assert len(files)==10
    subprocess.run(['iverilog','-g2012','-DSIM','-DPPE_PORTABLE_RAM','-s','loader','-o',
                    folder/'test.vvp',*files,folder/'observation.v',HERE/'loader.sv'],check=True)
    trials={'selected':['serial','interleaved','unrolled','fast','pair'],'release':['pair']}
    rows=[]
    for mode in trials.get(name,['fast']):
        target=folder/mode
        target.mkdir()
        source=directory/'images'/mode
        boot=source/('enh2.boot' if mode=='pair' else 'enh4.boot')
        (target/'wire.hex').write_text(''.join(f'{b:02x}\n' for b in boot.read_bytes()))
        shutil.copyfile(SOURCE/'rom.hex',target/'rom.hex')
        for file in source.glob('*.hex'):
            shutil.copyfile(file,target/file.name)
        cmd=['vvp','-N',folder/'test.vvp']
        if mode=='pair':
            cmd.append('+pair')
        log=subprocess.check_output(cmd,cwd=target,text=True,timeout=180)
        (target/'result.txt').write_text(log)
        result=re.findall(r'^PASS ([0-9 ]+)$',log,re.M)
        assert len(result)==1
        row=dict(zip(NAMES,map(int,result[0].split()),strict=True))
        transactions=[list(map(lambda x:int(x,16),line[1:]))
                      for line in csv.reader((target/'io.csv').read_text().splitlines())]
        assert row['mmio']==len(transactions)
        assert transactions[-3:]==[[0x4028,15,15],[0x4028,0,0],[0x402c,15,1]]
        assert not any(0x4080<=a<=0x408c and be!=15 for a,be,data in transactions)
        requests=json.dumps(transactions,separators=(',',':')).encode()
        rec=dict(core=name,image=mode,host_bytes=(source/'host.bin').stat().st_size,**row,
                 mmio_sha256=hashlib.sha256(requests).hexdigest(),boot_sha256=sha(boot))
        print(name,mode,*list(rec.values())[2:11],flush=True)
        rows.append(rec)
    return rows


def main():
    if not __debug__:
        raise SystemExit('Assertions required')
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('output',type=Path,help='new directory')
    ap.add_argument('--reference',type=Path,help='release checkout 31c4024 with src/')
    args=ap.parse_args()
    directory=args.output.resolve()
    directory.mkdir()
    subprocess.run(['python3','-IB',SOURCE/'build.py','--with-pair',directory/'images'],
                   check=True,stdout=subprocess.DEVNULL)
    runs=[(name,params,directory,ROOT/'src') for name,params in OPTIONS.items()]
    if args.reference:
        src=args.reference.resolve()/'src'
        reference=json.loads((ROOT/'evidence/v10/board/manifest.json').read_text())['release']['rtl']
        for file,sig in reference.items():
            assert sha(src/file)==sig
        runs.append(('release',[],directory,src))
    print('core image host_bytes',*NAMES,flush=True)
    with ThreadPoolExecutor(3) as jobs:
        results=[r for group in jobs.map(lambda x:variant(*x),runs) for r in group]
    for mode in ('fast','pair'):
        rows=[r for r in results if r['image']==mode]
        assert len({r['cycles'] for r in rows})==1
        assert len({r['mmio_sha256'] for r in rows})==1
        if mode=='pair':
            assert len({r['launch'] for r in rows})==1
    with (directory/'cycles.csv').open('w') as out:
        w=csv.DictWriter(out,list(results[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(results)
    print('PASS all 512 SPI replies per run, command order and final ARM/read/FIRE')


if __name__=='__main__':
    main()
