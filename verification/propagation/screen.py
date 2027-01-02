#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Compile one functional or propagation view and check selected chip-clock duties."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess

HERE=Path(__file__).resolve().parent
PATTERN=r'PASS samples=(\d+) high_ps=(\d+) injected=(\d+) releases=(\d+) latest_ps=(\d+) index=(\d+)'
KEYS=['samples','high_ps','injected','releases','latest_ps','index']


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def run(output,name,args):
    with (output/(name+'.log')).open('wb') as log:
        subprocess.run(args,stdout=log,stderr=subprocess.STDOUT,cwd=output,check=True)


def main():
    if not __debug__:
        raise SystemExit('Enable assertions')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('netlist',type=Path)
    p.add_argument('vectors',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--jobs',type=int,default=1)
    p.add_argument('--high',type=int,choices=(9000,10000,11000),action='append')
    p.add_argument('--control',action='store_true',help='also invert one comparison bit')
    a=p.parse_args()
    folder=a.output.resolve()
    folder.mkdir(parents=True)
    pins=folder/'vectors.hex'
    shutil.copyfile(a.vectors,pins)
    words=[int(v,16) for v in pins.read_text().split()]
    n=len(words)
    releases=sum(((v&~w&(v>>8)&(w>>8))&255).bit_count() for v,w in zip(words,words[1:]))
    assert (n,releases) in ((176792,92),(130327,0),(130327,512)),(n,releases)
    lib=Path(os.environ['PDK_ROOT']).resolve()/'ihp-sg13cmos5l/libs.ref'
    cells=lib/'sg13cmos5l_stdcell/verilog'
    ram=lib/'sg13cmos5l_sram/verilog'
    models=[cells/('sg13cmos5l_'+s+'.v') for s in ('udp','stdcell')]
    models.extend(ram/f'RM_IHPSG13_1P_{t}_bm_bist.v' for t in
                  ('core_behavioral','256x16_c2','512x32_c2','1024x32_c2'))
    netlist=a.netlist.resolve()
    bench=HERE/'replay.sv'
    result=dict(bench=sha(bench),input=sha(pins),netlist=sha(netlist),
                models={p.name:sha(p) for p in models})
    run(folder,'compile',['iverilog','-g2012','-DGL_TEST','-DFUNCTIONAL','-DSIM','-s','pin_screen',
                          f'-Ppin_screen.N={n}',f'-Ppin_screen.EXPECT_RELEASES={releases}',
                          *models,netlist,bench,'-o','sim.vvp'])
    def trial(case):
        high,inject=case
        name=f'run-{high}-{inject}'
        run(folder,name,['vvp','-N','sim.vvp',f'+HIGH={high}',f'+INJECT={inject}'])
        text=(folder/(name+'.log')).read_text()
        item,=re.findall(PATTERN,text)
        num=tuple(map(int,item))
        assert num[:4]==(n,high,inject,releases)
        assert text.count('sample 9007 wanted=')==inject
        assert 0<num[4]<=16000 and 0<num[5]<n
        print(name,*num,flush=True)
        return dict(zip(KEYS,num,strict=True))
    cases=[(h,0) for h in sorted(set(a.high or [9000,10000,11000]))]
    if a.control:
        cases.append((10000,1))
    with ThreadPoolExecutor(max_workers=a.jobs) as jobs:
        result['cases']=list(jobs.map(trial,cases))
    assert sha(pins)==sha(a.vectors)==result['input'] and sha(netlist)==result['netlist']
    (folder/'result.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':
    main()
