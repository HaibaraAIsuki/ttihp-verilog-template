"""Run a bounded complete transaction on the assembled I²C controller image."""
import argparse
from pathlib import Path
import subprocess
from tools.programs import i2c_source
from tools.assembler import assemble


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--host-byte',type=lambda x:int(x,0),default=-1,help='fix host payload, default symbolic')
    p.add_argument('--target-byte',type=lambda x:int(x,0),default=-1,help='fix returned payload, default symbolic')
    p.add_argument('--read',action='store_true')
    p.add_argument('--khz',choices=(100,400),type=int,default=400)
    p.add_argument('--nack',choices=(-1,0,1,2),type=int,default=-1)
    p.add_argument('--stretch',choices=range(501),type=int,default=0)
    p.add_argument('--stretch-at',choices=range(1,41),type=int,default=12)
    p.add_argument('--filtered',action='store_true')
    p.add_argument('--compact-memory',action='store_true',
                   help='prove address/data of every upload write and specialize verified initialized words')
    p.add_argument('--solver',choices=['btor','abc'],default='btor')
    p.add_argument('--task',choices=['bmc','cover'],default='bmc')
    p.add_argument('--mutant',choices=['none','wrong-address','wrong-order','no-stop','short-low'],default='none')
    p.add_argument('--core',type=Path)
    p.add_argument('--out',type=Path,default=Path('runs/verification/i2c-frame-formal'))
    a=p.parse_args();root=Path(__file__).resolve().parents[2]
    if not(-1<=a.host_byte<256 and -1<=a.target_byte<256):p.error('fixed byte outside range')
    if not a.read and a.nack==2:p.error('write has two ACK slots')
    if a.mutant=='wrong-order' and not a.read:p.error('change SAMPLE in read image')
    label=f'{"read" if a.read else "write"}-{a.khz}-nack{a.nack}-s{a.stretch}at{a.stretch_at}-filter{int(a.filtered)}-{a.mutant}'
    if a.core:label+='-'+a.core.parent.name
    if a.solver!='btor':label+='-'+a.solver
    if a.compact_memory:label+='-rom'
    if a.host_byte>=0:label+=f'-h{a.host_byte:02x}'
    if a.target_byte>=0:label+=f'-t{a.target_byte:02x}'
    out=(a.out/label).resolve();out.mkdir(parents=True,exist_ok=True)
    source=i2c_source(a.read,0x52,a.khz)
    if a.mutant=='wrong-address':source=source.replace('TXIMM 164','TXIMM 166')
    elif a.mutant=='wrong-order':source=source.replace('SAMPLE 1, MSB','SAMPLE 1, LSB')
    elif a.mutant=='no-stop':source=source.replace('DRIVE 2, 2, 2\nWAIT 1, 1, 512','DRIVE 2, 0, 2\nWAIT 1, 1, 512')
    elif a.mutant=='short-low':source=source.replace('DELAY 69','DELAY 49')
    words=assemble(source)
    (out/'image.vh').write_text(''.join(f"6'd{i}: image=16'h{w:04x};\n" for i,w in enumerate(words)))
    # Include loading, all clocks at the indicated class, STOP and bus-free time.
    slots=(2+2*a.read) if a.nack<0 else a.nack+1
    ceiling=(len(words)+40 + (9*slots+4)*(140 if a.khz==400 else 530)
             + (a.stretch if a.stretch else 0))
    core=(a.core or root/'experiments/pad_release/ppe_engine.v').resolve()
    memory=Path(__file__).resolve().with_name('uploaded_rom.sv')
    read=(f'read -formal -sv -D WORDS={len(words)} uploaded_rom.sv\nread_verilog ppe_sample_filter.v ppe_engine.v'
          if a.compact_memory else 'read_verilog -D PPE_PORTABLE_RAM ppe_sample_filter.v ppe_engine.v')
    cfg=f"""[options]
mode {a.task}
depth {ceiling+4}
[engines]
{'btor btormc' if a.solver=='btor' else 'abc bmc3'}
[script]
{read}
read -formal -sv -D WORDS={len(words)} -D DO_READ={int(a.read)} -D HOST_BYTE={a.host_byte} -D TARGET_BYTE={a.target_byte} -D KHZ={a.khz} -D FILTER={int(a.filtered)} -D LIMIT={ceiling} -D NACK={a.nack} -D EXTRA={a.stretch} -D STRETCH_AT={a.stretch_at} check.sv
prep -flatten -top i2c_frame_formal
[files]
{core}
{root/'experiments/filter/ppe_sample_filter.v'}
{Path(__file__).resolve().with_name('check.sv')}
{out/'image.vh'}
{str(memory) if a.compact_memory else ''}
"""
    f=out/(a.task+'.sby');f.write_text(cfg)
    subprocess.run(['sby','-f','-d',str(out/a.task),str(f)],check=True)


if __name__=='__main__':main()
