"""Bound the exact public-port v4c UART RX program under per-bit timing drift."""
import argparse
from pathlib import Path
import subprocess
from tools.programs import uart_rx


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--task',choices=['bmc','cover'],default='bmc')
    p.add_argument('--arm',type=int,choices=range(510),default=31)
    p.add_argument('--revision',choices=['v4c','v4d','v5'],default='v4d')
    p.add_argument('--out',type=Path,default=Path('runs/verification/uart-formal'))
    a=p.parse_args();root=Path(__file__).resolve().parents[2];out=(a.out/f'{a.revision}-arm{a.arm}').resolve()
    out.mkdir(parents=True,exist_ok=True)
    words=uart_rx(115200)
    (out/'uart_image.vh').write_text(''.join(f"6'd{i}: image=16'h{w:04x};\n" for i,w in enumerate(words)))
    core=root/'experiments'/dict(v4c='sram_c',v4d='pad_release',v5='sram_idle')[a.revision]/'ppe_engine.v'
    tool='btor btormc'
    script=f"""[options]
mode {a.task}
depth {len(words)+7+a.arm+4454}
[engines]
{tool}
[script]
read_verilog -D PPE_PORTABLE_RAM ppe_sample_filter.v ppe_engine.v
read -formal -sv -D UART_WORDS={len(words)} -D ARM_TICKS={a.arm} check.sv
prep -flatten -top uart_frame_formal
[files]
{core}
{root/'experiments/filter/ppe_sample_filter.v'}
{Path(__file__).resolve().with_name('check.sv')}
{out/'uart_image.vh'}
"""
    sb=out/(a.task+'.sby');sb.write_text(script)
    subprocess.run(['sby','-f','-d',str(out/a.task),str(sb)],check=True)


if __name__=='__main__':main()
