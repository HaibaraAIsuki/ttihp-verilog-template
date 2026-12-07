"""Build executable PPE programs. Each body specifies clocks between output edges."""
from pathlib import Path
import sys
import binascii
import subprocess as sp
here=Path(__file__).resolve().parent
root=here.parents[2]
out=root/'runs/v8plus/clocked'
sys.path.insert(0,str(root))
from tools import assembler

def half(clocks,*ops):
    remaining=clocks-len(ops)
    assert remaining>0
    return [*ops,f'DELAY {remaining}']

def sensor(biss):
    # First falling edge latches position. The encoder updates after rising.
    p=['DRIVE 1,1,1','DELAY 1500']
    checks=['','EXPECT 1,0','EXPECT 1,1','EXPECT 1,0'] if biss else []
    for i in range(len(checks)+(24 if biss else 16)+1):
        p+=half(50,'DRIVE 1,0,1')
        j=i-len(checks)
        op=checks[i] if j<0 else 'EXPECT 1,0' if i==len(checks)+(24 if biss else 16) else 'SAMPLE 1,MSB'
        post=[op] if op else []
        if op.startswith('SAMPLE') and j%8==7:post+=['RXPUT 128']
        p+=['DRIVE 1,1,1','DELAY 24']+half(25,*post)
    return p+['DELAY 1500','END']

def memory(quad,address):
    h=25 if quad else 50
    command=0x6b000000|address if quad else 0x180|address
    p=['DRIVE 11,8,11','DELAY 50'] if quad else ['DRIVE 11,0,11','DELAY 50']
    cs=0 if quad else 8
    for i in reversed(range(32 if quad else 9)):
        p+=half(h,f'DRIVE 11,{cs|((command>>i&1)<<1)},11')
        p+=['DRIVE 1,1,1','DELAY '+str(h-1)] if quad or i else ['DRIVE 1,1,1','DELAY 24','EXPECT 2,0','DELAY 24']
    if quad:
        p+= (half(h,'DRIVE 3,0,1')+half(h,'DRIVE 1,1,1'))*8
        p+= (half(h,'DRIVE 1,0,1')+half(h,'DRIVE 1,1,1','SAMPLE 2,MSB','SAMPLE 1,MSB'))*4
    else:
        for i in range(16):
            p+=half(h,'DRIVE 3,0,1')+['DRIVE 1,1,1','DELAY 24']
            p+=half(25,'SAMPLE 2,MSB',*(['RXPUT 128'] if i%8==7 else []))
    return p+['DRIVE 1,0,1','DELAY 50',f'DRIVE 8,{8-cs},8','DELAY 50','END']

def quad_aux():
    return ['WAIT 3,0,511','COUNT 40','skip:','WAIT 2,1,100','WAIT 2,0,100','LOOP skip',
            'COUNT 4','capture:','WAIT 2,1,100','SAMPLE 1,MSB','SAMPLE 0,MSB','WAIT 2,0,100','LOOP capture','END']

def debug():
    # Start with 56 clocked ones, then two idle cycles and a DP IDCODE request.
    p=['COUNT 56','reset:','DRIVE 3,2,3','DELAY 49','DRIVE 1,1,1','DELAY 48','LOOP reset']
    for x in [0,0]+[(0xa5>>i)&1 for i in range(8)]:
        p+=half(50,f'DRIVE 3,{2*x},3')+half(50,'DRIVE 1,1,1')
    free='DRIVE 3,0,1'
    up='DRIVE 1,1,1'
    turn=half(50,free)+half(50,up)
    ack=half(50,free)+[up,'DELAY 24','SAMPLE 1,LSB','DELAY 24']
    p+=turn+ack[:-1]+['DELAY 23','BRPIN 1,0,negative']+ack*2
    for i in range(4):
        # Put the previous byte (initially the three-bit ACK) before the loop.
        # First bit uses the low phase for housekeeping; seven repeat.
        p+=half(50,free,'RXPUT 128','COUNT 7')+[up,'DELAY 24','SAMPLE 1,LSB','DELAY 24']
        p+=[f'b{i}:']+half(50,free)+[up,'DELAY 24','SAMPLE 1,LSB','DELAY 23',f'LOOP b{i}']
    p+=half(50,free,'RXPUT 128')+[up,'DELAY 24','SAMPLE 1,LSB','DELAY 24']
    idle=(half(50,'DRIVE 3,0,3')+half(50,up))*2+['DRIVE 3,0,3','DELAY 50','END']
    return p+turn+idle+['negative:']+ack*2+half(50,free,'RXPUT 128')+half(50,up)+idle

def build(name,address=0):
    d=out/f'{name}_{address:x}'
    d.mkdir(exist_ok=True)
    src=debug() if name=='swd' else sensor(name=='biss') if name in ('ssi','biss') else memory(name=='qspi',address)
    programs={'main_image':src,'uart':(root/'programs/uart_tx.ppe').read_text().splitlines()}
    if name=='qspi':programs['aux']=quad_aux()
    text=''
    for label,lines in programs.items():
        source='\n'.join(lines)+'\n'
        (d/f'{label}.ppe').write_text(source)
        words=assembler.assemble(source,encoder=assembler.encode_v6,limit=256)
        crc=binascii.crc_hqx(b''.join(w.to_bytes(2,'big') for w in words),65535)
        text+=f'constexpr ppe::u16 {label}_data[]={{'+','.join(map(hex,words))+'};\n'
        text+=f'constexpr ppe::Image {label}={{{label}_data,{len(words)},{crc}}};\n'
    (d/'case.hpp').write_text(text)
    cross='riscv64-unknown-elf-'
    sp.run([cross+'g++','-march=rv32i','-mabi=ilp32','-std=c++17','-Os','-ffreestanding','-nostdlib',
        '-fno-exceptions','-fno-rtti','-msmall-data-limit=0','-Wall','-Wextra','-Werror',
        '-DHARTS=1','-DLANES=4',f'-DQUAD={int(name=="qspi")}',f'-DSWD={int(name=="swd")}',f'-DBISS={int(name=="biss")}',
        '-I',root/'experiments/v8/sdk','-I',here.parent/'pinbench','-I',d,'-T',root/'experiments/v8/sdk/rv.ld',
        root/'experiments/v8/sdk/crt.S',here/'demo.cpp','-o',d/'fw.elf'],check=True)
    sp.run([cross+'objcopy','-O','binary',d/'fw.elf',d/'fw.bin'],check=True)
    blob=(d/'fw.bin').read_bytes().ljust(4096,b'\xa5')
    (d/'boot.bin').write_bytes(blob)
    return d
