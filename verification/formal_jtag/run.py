"""Check a complete JTAG transaction against an independent TAP state machine."""
import argparse
from pathlib import Path
import subprocess
from tools.assembler import assemble
from tools.programs import jtag_source


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--task',choices=['bmc','cover'],default='bmc')
    p.add_argument('--max-lag',type=int,choices=range(24),default=19)
    p.add_argument('--mutant',action='store_true',help='omit one of five Test-Logic-Reset clocks')
    p.add_argument('--out',type=Path,default=Path('runs/verification/jtag-formal'))
    a=p.parse_args();root=Path(__file__).resolve().parents[2]
    out=(a.out/f'lag{a.max_lag}{"-mutant" if a.mutant else ""}').resolve()
    out.mkdir(parents=True,exist_ok=True)
    source=jtag_source()
    if a.mutant: source=source.replace('COUNT 5\n','COUNT 4\n')
    words=assemble(source)
    (out/'jtag_image.vh').write_text(''.join(f"6'd{i}: image=16'h{w:04x};\n" for i,w in enumerate(words)))
    cfg=f"""[options]
mode {a.task}
depth 1533
[engines]
btor btormc
[script]
read_verilog -D PPE_PORTABLE_RAM ppe_sample_filter.v ppe_engine.v
read -formal -sv -D WORDS={len(words)} -D MAX_LAG={a.max_lag} check.sv
prep -flatten -top jtag_scan_formal
[files]
{root/'experiments/pad_release/ppe_engine.v'}
{root/'experiments/filter/ppe_sample_filter.v'}
{Path(__file__).resolve().with_name('check.sv')}
{out/'jtag_image.vh'}
"""
    f=out/(a.task+'.sby');f.write_text(cfg)
    subprocess.run(['sby','-f','-d',str(out/a.task),str(f)],check=True)


if __name__=='__main__':main()
