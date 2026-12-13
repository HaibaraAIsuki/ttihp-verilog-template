"""Build a 512 kHz controller with a one-bit-wide leading frame mark."""
from pathlib import Path
import sys, binascii, subprocess as sp
here=Path(__file__).resolve().parent
root=here.parents[2]
out=root/'runs/v8plus/tdm8'
sys.path.insert(0,str(root))
from tools import assembler

def tdm_ppe():
    # 49.152 MHz reference, 96 clocks per bit. Every eighth byte's LSB
    # coincides with the framing pulse for the next group of eight slots.
    p=['DRIVE 7,1,7','DELAY 64','DRIVE 7,2,7','DELAY 47','DRIVE 1,1,1',
       'DELAY 44','COUNT 7','TXGET 1','start:','DELAY 1']
    for i in range(8):
        p += [f'b{i}:','DRIVE 3,0,3','TXBIT 2,MSB','DELAY 46',
              'DRIVE 1,1,1','SAMPLE 3,MSB','DELAY 45',f'LOOP b{i}',
              f'DRIVE 3,{2 if i==7 else 0},3','TXBIT 2,MSB','DELAY 46',
              'DRIVE 1,1,1','SAMPLE 3,MSB','RXPUT 1']
        if i<7:p+=['DELAY 43','COUNT 7','TXGET 1']
        else:p+=['DELAY 40','BRPIN 1,1,done','COUNT 7','TXGET 1','JUMP start',
                  'done:','DELAY 4','END']
    return p

def build(tag,tx,guarded):
    d=out/tag
    d.mkdir(exist_ok=True)
    text=f'#define GUARDED {int(guarded)}\n'
    programs={'audio':tdm_ppe(),'marker':['DRIVE 1,1,1','DELAY 4096','END'],
              'uart':(root/'programs/uart_tx.ppe').read_text().replace('433','127').replace('432','126').splitlines()[1:]}
    for label,lines in programs.items():
        asm='\n'.join(lines)+'\n'
        (d/f'{label}.ppe').write_text(asm)
        words=assembler.assemble(asm,encoder=assembler.encode_v6,limit=256)
        crc=binascii.crc_hqx(b''.join(w.to_bytes(2,'big') for w in words),65535)
        text+=f'constexpr ppe::u16 {label}_data[]={{'+','.join(map(hex,words))+'};\n'
        text+=f'constexpr ppe::Image {label}={{{label}_data,{len(words)},{crc}}};\n'
    text+='constexpr ppe::u8 samples[]={'+','.join(map(str,tx))+'};\n'
    (d/'program.hpp').write_text(text)
    cross='riscv64-unknown-elf-'
    sp.run([cross+'g++','-march=rv32i','-mabi=ilp32','-std=c++17','-Os','-ffreestanding','-nostdlib',
        '-fno-exceptions','-fno-rtti','-msmall-data-limit=0','-Wall','-Wextra','-Werror','-fstack-usage',
        '-DHARTS=1','-DLANES=4','-I',root/'experiments/v8/sdk',
        '-I',here.parent/'pinbench','-I',d,'-T',root/'experiments/v8/sdk/rv.ld',
        root/'experiments/v8/sdk/crt.S',here/'demo.cpp','-o',d/'fw.elf'],check=True,cwd=d)
    sp.run([cross+'objcopy','-O','binary',d/'fw.elf',d/'fw.bin'],check=True)
    blob=(d/'fw.bin').read_bytes().ljust(4096,b'\xa5')
    assert len(blob)==4096
    (d/'boot.bin').write_bytes(blob)
    return d
