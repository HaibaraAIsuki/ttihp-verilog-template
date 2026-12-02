"""Bound one actual bus-clear program against an independent open-drain target."""
import argparse
from pathlib import Path
import subprocess
from tools.i2c_recovery import bus_clear_source
from tools.assembler import assemble


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--case',choices=['idle','recover','stuck-sda','stuck-scl','stuck-stop'],default='recover')
    p.add_argument('--khz',choices=[100,400],type=int,default=400)
    p.add_argument('--filtered',action='store_true')
    p.add_argument('--release',choices=range(10),type=int,default=0,
                   help='0 means symbolic 1..9; otherwise restrict the recovery pulse')
    p.add_argument('--stretch',choices=range(9),type=int,default=4,
                   help='maximum independently varying extra SCL low ticks per clock')
    p.add_argument('--solver',choices=['abc','btor'],default='abc')
    p.add_argument('--core',type=Path,help='select compatible engine source')
    p.add_argument('--task',choices=['bmc','cover'],default='bmc')
    p.add_argument('--mutant',choices=['none','eight','early-stop','short-low'],default='none')
    p.add_argument('--out',type=Path,default=Path('runs/verification/i2c-clear-formal'))
    a=p.parse_args();root=Path(__file__).resolve().parents[2]
    label=f'{a.case}-{a.khz}-{int(a.filtered)}-n{a.release}-s{a.stretch}-{a.mutant}'
    if a.solver!='btor':label+='-'+a.solver
    if a.core:label+='-'+a.core.parent.name
    out=(a.out/label).resolve()
    out.mkdir(parents=True,exist_ok=True)
    src=bus_clear_source(a.khz)
    if a.mutant=='eight':src=src.replace('COUNT 9','COUNT 8')
    if a.mutant=='early-stop':src=src.replace('BRPIN 1, 1, stop','BRPIN 1, 1, idle')
    if a.mutant=='short-low':src=src.replace('DELAY 70\nDRIVE 1','DELAY 55\nDRIVE 1')
    words=assemble(src)
    (out/'image.vh').write_text(''.join(f"6'd{i}: image=16'h{w:04x};\n" for i,w in enumerate(words)))
    ceiling=550 if a.case=='stuck-scl' else (300 if a.case=='idle' else (6000 if a.khz==100 else 2110))
    if a.case in ('recover','stuck-stop') and a.release:
        # Bound the known number of low/high slots, filter and synchronizer latency,
        # final bus-free interval (or SCL wait timeout), plus the host download.
        regular=535 if a.khz==100 else 150
        ceiling=min(ceiling,70+(a.release+1)*(regular+a.stretch)+(265 if a.khz==100 else 90)+
                    (512 if a.case=='stuck-stop' else 0))
    core=(a.core or root/'experiments/pad_release/ppe_engine.v').resolve()
    cfg=f"""[options]
mode {a.task}
depth {ceiling+4}
[engines]
{'btor btormc' if a.solver=='btor' or a.task=='cover' else 'abc bmc3'}
[script]
read_verilog -D PPE_PORTABLE_RAM ppe_sample_filter.v ppe_engine.v
read -formal -sv -D WORDS={len(words)} -D KIND={['idle','recover','stuck-sda','stuck-scl','stuck-stop'].index(a.case)} -D KHZ={a.khz} -D FILTER={int(a.filtered)} -D LIMIT={ceiling} -D STRETCH={a.stretch} -D RELEASE={a.release} check.sv
prep -flatten -top clear_formal
[files]
{core}
{root/'experiments/filter/ppe_sample_filter.v'}
{Path(__file__).resolve().with_name('check.sv')}
{out/'image.vh'}
"""
    f=out/(a.task+'.sby');f.write_text(cfg)
    subprocess.run(['sby','-f','-d',str(out/a.task),str(f)],check=True)


if __name__=='__main__':main()
