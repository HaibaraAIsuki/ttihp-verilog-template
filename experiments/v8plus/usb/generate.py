"""Two independently loadable PPE profiles for digital low-speed USB tests."""
from pathlib import Path
import sys,binascii,subprocess as sp
here=Path(__file__).resolve().parent
root=here.parents[2]
out=root/'runs/v8plus/usb'
sys.path.insert(0,str(root))
from tools import assembler

def observe(symbol):
    return [f'EXPECT 0,{symbol&1}',f'EXPECT 1,{symbol>>1}','DELAY 30']

def program(responder):
    p=['DRIVE 4,4,4','WAIT 0,1,512','DELAY 12']
    for level in [1,2,1,2,1,2,1,1]:p+=observe(level)
    if responder:
        # Specialize address 5, EP 1, IN. Unstuffed token 69 85 60.
        level=1
        for octet in [0x69,0x85,0x60]:
            for i in range(8):
                if not (octet>>i)&1:level=3-level
                p+=observe(level)
        p+=observe(0)+observe(0)+observe(2)+['DELAY 64']
        # Unstuffed NAK packet. Both line outputs change on the same edge.
        level=2
        for octet in [0x80,0x5a]:
            for i in range(8):
                if not (octet>>i)&1:level=3-level
                p+=[f'DRIVE 3,{level},3','DELAY 31']
        p+=['DRIVE 3,0,3','DELAY 63','DRIVE 3,2,3','DELAY 31','END']
        return p
    p+=['octet:']
    for i in range(8):
        p += [f'BRPIN 0,1,k{i}',f'BRPIN 1,0,eop{i}',f'JUMP sample{i}',
              f'k{i}:','EXPECT 1,0','DELAY 1',f'sample{i}:','SAMPLE 0,LSB']
        p+=['DELAY 28'] if i<7 else ['DELAY 26','RXPUT 1','JUMP octet']
    for i in range(8):p+=[f'eop{i}:',f'COUNT {8-i}','JUMP finish']
    # Send the partial byte. During the two SE0 cells zero the shift register,
    # then form a unary length marker from D- on the idle J cell.
    p+=['finish:','RXPUT 128']+['SAMPLE 0,MSB']*8+['DELAY 30','EXPECT 0,0','EXPECT 1,0',
       'DELAY 30','EXPECT 0,0','EXPECT 1,1','mark:','SAMPLE 1,MSB','LOOP mark','END']
    return p

def build(responder):
    d=out/('nak' if responder else 'rx')
    d.mkdir(exist_ok=True)
    uart=(root/'programs/uart_tx.ppe').read_text().replace('433','127').replace('432','126').splitlines()[1:]
    text=''
    for name,lines in [('uart',uart),('receiver',program(responder))]:
        asm='\n'.join(lines)+'\n'
        (d/f'{name}.ppe').write_text(asm)
        words=assembler.assemble(asm,encoder=assembler.encode_v6,limit=256)
        crc=binascii.crc_hqx(b''.join(w.to_bytes(2,'big') for w in words),65535)
        text+=f'constexpr ppe::u16 {name}_data[]={{'+','.join(map(hex,words))+'};\n'
        text+=f'constexpr ppe::Image {name}={{{name}_data,{len(words)},{crc}}};\n'
    (d/'program.hpp').write_text(text)
    cross='riscv64-unknown-elf-'
    sp.run([cross+'g++','-march=rv32i','-mabi=ilp32','-std=c++17','-Os','-ffreestanding','-nostdlib',
        '-fno-exceptions','-fno-rtti','-msmall-data-limit=0','-Wall','-Wextra','-Werror',
        '-DHARTS=1','-DLANES=4',f'-DRESPOND={int(responder)}','-I',root/'experiments/v8/sdk',
        '-I',here.parent/'pinbench','-I',d,'-T',root/'experiments/v8/sdk/rv.ld',
        root/'experiments/v8/sdk/crt.S',here/'demo.cpp','-o',d/'fw.elf'],check=True)
    sp.run([cross+'objcopy','-O','binary',d/'fw.elf',d/'fw.bin'],check=True)
    blob=(d/'fw.bin').read_bytes().ljust(4096,b'\xa5')
    (d/'boot.bin').write_bytes(blob)
    return d
