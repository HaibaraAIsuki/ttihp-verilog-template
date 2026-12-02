"""Check a complete JTAG transaction against an independent TAP state machine."""
import argparse
from pathlib import Path
import subprocess
from tools.assembler import assemble
from tools.programs import jtag_source
from tools.jtag_timing import margin_scan_source
from verification.protocols import TAP


def window_schedule(words):
    """Execute the documented timing subset independently to predict eight DR rises."""
    pc=0;count=0;ret=None;tap='reset';pins=0;time=len(words)+5;windows=[]
    while True:
        w=words[pc]; op,imm=w>>12,w&4095;pc+=1;time+=1
        if op==0:break
        if op==1:time+=imm
        elif op==2:
            prior=pins
            mask=imm>>8;value=(imm>>4)&15
            pins=(pins&~mask)|(value&mask)
            if pins&1 and not prior&1:
                if tap=='shift_dr':windows.append(time)
                tap=TAP[tap][pins>>1&1]
        elif op==6:count=imm
        elif op==7:
            count-=1
            if count:pc=imm
        elif op==11:
            assert ret is None;ret=pc;pc=imm
        elif op==12:
            assert ret is not None;pc,ret=ret,None
        elif op not in (4,5,10):raise ValueError(f'unsupported timing opcode {op}')
        if time>1700:raise AssertionError('scan timing program did not terminate')
    assert len(windows)==8 and tap=='idle'
    return windows


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--aperture',choices=['old','new'])
    p.add_argument('--setup',type=int,default=1,choices=range(11))
    p.add_argument('--filtered',action='store_true')
    p.add_argument('--core',type=Path,help='alternative interface-compatible RTL')
    p.add_argument('--task',choices=['bmc','cover'],default='bmc')
    p.add_argument('--max-lag',type=int,choices=range(24),default=19)
    p.add_argument('--mutant',action='store_true',help='omit one of five Test-Logic-Reset clocks')
    p.add_argument('--out',type=Path,default=Path('runs/verification/jtag-formal'))
    a=p.parse_args();root=Path(__file__).resolve().parents[2]
    clause=(f'{a.aperture}-setup{a.setup}-filter{int(a.filtered)}' if a.aperture else f'lag{a.max_lag}')
    if a.core:clause+='-'+a.core.parent.name
    out=(a.out/(clause+('-mutant' if a.mutant else ''))).resolve()
    out.mkdir(parents=True,exist_ok=True)
    source=margin_scan_source(filtered=a.filtered) if a.aperture=="new" else jtag_source()
    if a.mutant: source=source.replace('COUNT 5\n','COUNT 4\n')
    words=assemble(source)
    (out/'jtag_image.vh').write_text(''.join(f"6'd{i}: image=16'h{w:04x};\n" for i,w in enumerate(words)))
    defines=''
    if a.aperture:
        windows=window_schedule(words)
        print('predicted DR rises',windows,flush=True)
        body=''.join(f"if(n>={edge-a.setup} && n<{edge}) raw_tdo=from_target[{i}];\n"
                     for i,edge in enumerate(windows))
        body+='\n'.join(f"if(n=={edge}) expected_shift=1; " for edge in windows)
        (out/'jtag_windows.vh').write_text(body+'\n')
        defines=f'-D RAW_APERTURE -D FILTERED={int(a.filtered)}'
    else: (out/'jtag_windows.vh').write_text('// no external window schedule\n')
    core=(a.core or root/'experiments/pad_release/ppe_engine.v').resolve()
    cfg=f"""[options]
mode {a.task}
depth 1533
[engines]
btor btormc
[script]
read_verilog -D PPE_PORTABLE_RAM ppe_sample_filter.v ppe_engine.v
read -formal -sv -D WORDS={len(words)} -D MAX_LAG={a.max_lag} {defines} check.sv
prep -flatten -top jtag_scan_formal
[files]
{core}
{root/'experiments/filter/ppe_sample_filter.v'}
{Path(__file__).resolve().with_name('check.sv')}
{out/'jtag_image.vh'}
{out/'jtag_windows.vh'}
"""
    f=out/(a.task+'.sby');f.write_text(cfg)
    subprocess.run(['sby','-f','-d',str(out/a.task),str(f)],check=True)


if __name__=='__main__':main()
