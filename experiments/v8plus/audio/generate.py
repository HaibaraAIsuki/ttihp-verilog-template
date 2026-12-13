"""Build packed subframes and clocked PPE images for the cross01 pin harness."""
from pathlib import Path
import sys
import binascii
import subprocess as sp
here=Path(__file__).resolve().parent
root=here.parents[2]
out=root/'runs/v8plus/audio'
sys.path.insert(0,str(root))
from tools import assembler

def audio_ppe(tdm):
    slots=4 if tdm else 2
    half=24 if tdm else 48
    # A leading marker clock precedes the first MSB. At each subsequent
    # frame boundary the previous word's LSB doubles as the next marker.
    p=[f'DRIVE 7,{3 if not tdm else 1},7','DELAY 64',
       f'DRIVE 7,{2 if tdm else 0},7',f'DELAY {half-1}','DRIVE 1,1,1',f'DELAY {half-4}',
       'COUNT 7','TXGET 1','start:','DELAY 1']
    for byte in range(slots*2):
        ws=0 if tdm else int(byte>=2)
        end=int(byte==slots*2-1) if tdm else int(byte in (1,2))
        # Each repeated bit takes (half + half) clocks including LOOP.
        p += [f'bits{byte}:',f'DRIVE 3,{2*ws},3','TXBIT 2,MSB',f'DELAY {half-2}',
              'DRIVE 1,1,1','SAMPLE 3,MSB',f'DELAY {half-3}',f'LOOP bits{byte}',
              f'DRIVE 3,{2*end},3','TXBIT 2,MSB',f'DELAY {half-2}',
              'DRIVE 1,1,1','SAMPLE 3,MSB','RXPUT 1']
        if byte!=slots*2-1:p += [f'DELAY {half-5}','COUNT 7','TXGET 1']
        else:
            # The CPU supplies the exact number of frames. A second PPE
            # indicates the final one through UIO6, sampled on the final bit.
            p += [f'DELAY {half-8}','BRPIN 1,1,done','COUNT 7','TXGET 1','JUMP start',
                  'done:','DELAY 4','END']
    return p

def spdif_ppe():
    p=['frame:']
    for i in range(16):
        p+=['TXGET 1','COUNT 7',f'b{i}:','TXBIT 0,MSB','DELAY 10',f'LOOP b{i}','TXBIT 0,MSB']
        p+=['DELAY 9'] if i!=15 else ['DELAY 7','BRPIN 1,1,done','JUMP frame','done:','DELAY 3','END']
    return p

def pack(sample,first,right,c,bad):
    # 16-bit PCM aligned to the most significant 16 of the 24 payload bits.
    prefix=0xe4 if right else 0xe8 if first else 0xe2
    word=((sample&65535)<<8)|(c<<26)
    word|=((word.bit_count()&1)^bad)<<27
    level=0
    value=prefix
    for bit in range(28):
        level^=1
        value=(value<<1)|level
        level^=(word>>bit)&1
        value=(value<<1)|level
    return value.to_bytes(8,'big')

def build(kind,tag,samples,nframes=3):
    d=out/f'{kind}_{tag}'
    d.mkdir(exist_ok=True)
    optical=kind=='spdif'
    text=f'#define NFRAMES {nframes}\n'
    source=spdif_ppe() if optical else audio_ppe(kind=='tdm')
    programs={'audio':source,'marker':['DRIVE 1,1,1','DELAY 4096','END'],
              'uart':(root/'programs/uart_tx.ppe').read_text().replace('433','127').replace('432','126').splitlines()[1:]}
    for label,lines in programs.items():
        asm='\n'.join(lines)+'\n'
        (d/f'{label}.ppe').write_text(asm)
        words=assembler.assemble(asm,encoder=assembler.encode_v6,limit=256)
        crc=binascii.crc_hqx(b''.join(w.to_bytes(2,'big') for w in words),65535)
        text+=f'constexpr ppe::u16 {label}_data[]={{'+','.join(map(hex,words))+'};\n'
        text+=f'constexpr ppe::Image {label}={{{label}_data,{len(words)},{crc}}};\n'
    if optical:
        patterns=[]
        order=[]
        for i in range(nframes):
            l,r=samples[i%len(samples)]
            c=int(i in (24,25))
            pair=pack(l,i==0,False,c,False)+pack(r,False,True,c,tag=='parity' and i==nframes-1)
            if pair not in patterns:patterns.append(pair)
            order.append(patterns.index(pair))
        text+='constexpr ppe::u8 packets[][16]={'+','.join('{'+','.join(map(str,p))+'}' for p in patterns)+'};\n'
        text+='constexpr ppe::u8 order[]={'+','.join(map(str,order))+'};\n'
    else:
        tx=b''.join(w.to_bytes(2,'big') for w in samples)
        if tag=='empty':tx=tx[:-1]
        text+='constexpr ppe::u8 samples[]={'+','.join(map(str,tx))+'};\n'
    (d/'program.hpp').write_text(text)
    cross='riscv64-unknown-elf-'
    sp.run([cross+'g++','-march=rv32i','-mabi=ilp32','-std=c++17','-Os','-ffreestanding','-nostdlib',
        '-fno-exceptions','-fno-rtti','-msmall-data-limit=0','-Wall','-Wextra','-Werror',
        '-DHARTS=1','-DLANES=4',f'-DSPDIF={int(optical)}','-I',root/'experiments/v8/sdk',
        '-I',here.parent/'pinbench','-I',d,'-T',root/'experiments/v8/sdk/rv.ld',
        root/'experiments/v8/sdk/crt.S',here/'demo.cpp','-o',d/'fw.elf'],check=True)
    sp.run([cross+'objcopy','-O','binary',d/'fw.elf',d/'fw.bin'],check=True)
    blob=(d/'fw.bin').read_bytes().ljust(4096,b'\xa5')
    (d/'boot.bin').write_bytes(blob)
    return d
