"""Generate the real SPI image, then launch a bounded protocol-model check."""
import argparse
import hashlib
from pathlib import Path
import subprocess
from tools.programs import spi_source
from tools.assembler import assemble


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('mode',type=int,choices=range(4))
    p.add_argument('--task',choices=['bmc','cover'],default='bmc')
    p.add_argument('--solver',choices=['btor','abc','smtbmc'],default='btor')
    p.add_argument('--revision',choices=['v3','v4c','v4d','v5'], default='v4c')
    p.add_argument('--lag-max',type=int,choices=range(24),default=21)
    p.add_argument('--mutant',action='store_true',help='reverse MISO assembly direction for a negative control')
    p.add_argument('--out',type=Path,default=Path('runs/verification/spi-formal'))
    a=p.parse_args()
    root=Path(__file__).resolve().parents[2]
    label=f'{a.revision}-mode{a.mode}-lag{a.lag_max}-{a.solver}'+('-mutant' if a.mutant else '')
    out=(a.out/label).resolve();out.mkdir(parents=True,exist_ok=True)
    source=spi_source(a.mode)
    if a.mutant: source=source.replace('SAMPLE 2, MSB','SAMPLE 2, LSB')
    words=assemble(source)
    rtl=root/'experiments'/dict(v3='v3',v4c='sram_c',v4d='pad_release',v5='sram_idle')[a.revision]/'ppe_engine.v'
    inputs=str(rtl)
    read='read_verilog ppe_engine.v'
    if a.revision!='v3':
        inputs += '\n'+str(root/'experiments/filter/ppe_sample_filter.v')
        read='read_verilog -D PPE_PORTABLE_RAM ppe_sample_filter.v ppe_engine.v'
    (out/'spi_image.vh').write_text(''.join(f"6'd{i}: image=16'h{w:04x};\n" for i,w in enumerate(words)))
    solver={'btor':'btor btormc','abc':'abc bmc3','smtbmc':'smtbmc boolector'}[a.solver]
    if a.task=='cover':
        solver='smtbmc boolector'
    cfg=f"""[options]
mode {a.task}
depth 548
[engines]
{solver}
[script]
{read}
read -formal -sv -D SPI_MODE={a.mode} -D SPI_WORDS={len(words)} -D LAG_MAX={a.lag_max} check.sv
prep -flatten -top spi_transfer_formal
[files]
{inputs}
{Path(__file__).resolve().with_name('check.sv')}
{out/'spi_image.vh'}
"""
    file=out/f'{a.task}.sby';file.write_text(cfg)
    packed=b''.join(w.to_bytes(2,'big') for w in words)
    print('mode',a.mode,'words',len(words),'sha256',hashlib.sha256(packed).hexdigest(),flush=True)
    subprocess.run(['sby','-f','-d',str(out/a.task),str(file)],check=True)


if __name__=='__main__':main()
