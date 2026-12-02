"""Bound an autonomous UART reply using arbitrary input data and sender timing."""
import argparse
from pathlib import Path
import subprocess
from tools.assembler import assemble
from tools.resident import encode_v6


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--case',choices=['good','bad-stop','absent'],default='good')
    p.add_argument('--legacy',action='store_true',help='V5 must reject TXFROMRX')
    p.add_argument('--mutant',action='store_true',help='replace receive-to-transmit with stale host data')
    p.add_argument('--task',choices=['bmc','cover'],default='bmc')
    p.add_argument('--out',type=Path,default=Path('runs/verification/echo-formal'))
    a=p.parse_args();root=Path(__file__).resolve().parents[2]
    if a.legacy and a.mutant:p.error('use V5 illegal-op or V6 stale-data control separately')
    source=(root/'programs/uart_echo.ppe').read_text()
    if a.mutant:source=source.replace('TXFROMRX','TXRELOAD')
    words=assemble(source,encoder=encode_v6,limit=256)
    label=f'{a.case}-{"v5" if a.legacy else "v6"}'+('-mutant' if a.mutant else '')
    out=(a.out/label).resolve();out.mkdir(parents=True,exist_ok=True)
    (out/'image.vh').write_text(''.join(f"6'd{i}: image=16'h{w:04x};\n" for i,w in enumerate(words)))
    core=root/'experiments'/('sram_idle' if a.legacy else 'forward')/'ppe_engine.v'
    bound=625 if a.case=='absent' else 8900
    sby=f"""[options]
mode {a.task}
depth {bound+3}
[engines]
btor btormc
[script]
read_verilog -D PPE_PORTABLE_RAM ppe_sample_filter.v ppe_engine.v
read -formal -sv -D WORDS={len(words)} -D LAST={bound} -D BAD_STOP={int(a.case=='bad-stop')} -D ABSENT={int(a.case=='absent')} -D LEGACY={int(a.legacy)} check.sv
prep -flatten -top echo_formal
[files]
{core}
{root/'experiments/filter/ppe_sample_filter.v'}
{Path(__file__).resolve().with_name('check.sv')}
{out/'image.vh'}
"""
    f=out/(a.task+'.sby');f.write_text(sby)
    subprocess.run(['sby','-f','-d',str(out/a.task),str(f)],check=True)


if __name__=='__main__':main()
