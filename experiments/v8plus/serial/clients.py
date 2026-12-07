"""C+ serial-family clients. Run the four protocols against an independent pin peer."""
from pathlib import Path
import sys, random, subprocess as sp, json, binascii
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
sys.path.insert(0,str(HERE.parent/'protocols'))
from run import OUT, SDK, sha, assembler
from l2 import tick
from tools.programs import delays
from peer import plan, check_tx, response_wave, report_bytes

LAB=ROOT/'runs/v8plus/serial'
SEED=0xB0D512
LIMIT=4500000
# Bit clocks, data bits, stop bits, number of request characters.
config={11:(2604,8,2,8),12:(5208,7,2,17),15:(2604,8,1,2),26:(1600,8,1,6)}


def source(role):
    period,bits,stops,length=config[role]
    l=['DRIVE 1,1,1']
    if role==11:l += [delays(100300)]
    if role==15:l += ['DELAY 100','DRIVE 1,0,1',delays(13*period-1),'DRIVE 1,1,1',delays(2*period-4)]
    l += ['TXGET FOREVER','CALL tx']*length
    l += ['DELAY 3','DRIVE 1,1,0']
    if role==11:
        l += ['COUNT 200','gap:','EXPECT 1,1','DELAY 500','LOOP gap']
    l += ['idle:','BRPIN 1,1,idle','start:',delays(period//2-1),'EXPECT 1,0',
          'COUNT '+str(bits),'rx:',delays(period-2),'SAMPLE 1,LSB','LOOP rx',
          delays(period-2),'EXPECT 1,1']
    if stops==2:l += [delays(period-1),'EXPECT 1,1']
    l += ['RXPUT 1']
    if role==11:
        l += ['COUNT 174','next:','BRPIN 1,0,start','DELAY 252','LOOP next',
              'COUNT 224','tail:','EXPECT 1,1','DELAY 255','LOOP tail','END']
    else:l += ['JUMP idle']
    l += ['tx:','COUNT '+str(bits),'DRIVE 1,0,1',delays(period-1),'data:',
          'TXBIT 0,LSB',delays(period-2),'LOOP data','DRIVE 1,1,1',delays(stops*period-5),'RET']
    return '\n'.join(l)+'\n'


def encoded(label,src):
    words=assembler.assemble(src,encoder=assembler.encode_v6,limit=256)
    crc=binascii.crc_hqx(b''.join(i.to_bytes(2,'big') for i in words),65535)
    return (f'static constexpr u16 {label}_words[]={{'+','.join(map(str,words))+'};\n'
            f'static constexpr Image {label}={{{label}_words,{len(words)},{crc}}};\n')


def build(d,role,identifier,address):
    d.mkdir(parents=True,exist_ok=True)
    src=source(role)
    (d/'serial.ppe').write_text(src)
    h=f'static constexpr unsigned role={role},address={address};\nstatic constexpr u8 identifier={identifier};\n'
    h+=encoded('program',src)+encoded('diagnostic',(ROOT/'programs/uart_tx.ppe').read_text())
    (d/'config.hpp').write_text(h)
    sp.run(['riscv64-unknown-elf-g++','-march=rv32i','-mabi=ilp32','-Os','-ffreestanding','-nostdlib',
            '-fno-exceptions','-fno-rtti','-fno-threadsafe-statics','-msmall-data-limit=0','-fno-use-cxa-atexit',
            '-Wall','-Wextra','-Werror','-DHARTS=1','-DLANES=4','-I',SDK,'-I',d,'-T',SDK/'rv.ld',
            SDK/'crt.S',HERE/'client.cpp','-o',d/'firmware.elf'],check=True,cwd=d)
    sp.run(['riscv64-unknown-elf-objcopy','-O','binary',d/'firmware.elf',d/'firmware.bin'],check=True)
    data=(d/'firmware.bin').read_bytes()
    assert len(data)<=3584
    blob=data.ljust(4096,b'\xa5')
    (d/'boot.bin').write_bytes(blob)
    wire=b''.join(blob[i:i+4][::-1] for i in range(0,4096,4))
    packet=wire+binascii.crc_hqx(wire,65535).to_bytes(2,'big')
    return bytes((128 if i<4096 else 144)|v for i,b in enumerate(packet) for v in (b>>4,b&15))


def trial(role,controls,case):
    for rst in (0,0,1,1,1,1):assert not tick(rst,0,255)&0xff00
    for ui in controls:
        raw=tick(1,ui,255)
        assert not raw&0xa0ff00
    assert raw>>16==0x51 and tick(1,64,255)>>16==0xc0
    runs=[]
    was=False
    waveform=b''
    start=0
    fault=False
    for n in range(1,LIMIT+1):
        sample=waveform[n-start] if start and n-start<len(waveform) else 255
        raw=tick(1,0,sample)
        oe=raw>>8&255
        status=raw>>16
        assert oe in (0,1) and status&0xd0==0xc0,(n,hex(raw))
        if status&8:fault=True
        if oe:
            if not was:runs.append(bytearray())
            runs[-1].append(raw&1)
        elif was and len(runs)==1:
            check_tx(role,runs[0],case)
            waveform=response_wave(role,case)
            start=n+1
        was=oe
        if status&0x21:break
    else:raise AssertionError((role,case['kind'],'deadline'))
    result=report_bytes(runs[1:])
    assert result==case['expect'],(role,case['kind'],n,result.hex(),case['expect'].hex(),fault)
    assert fault==(result[0]==1)
    assert status==(0xc1 if result[0] in (0,128) else 0xe0) and not oe
    return dict(kind=case['kind'],clocks=n,tx=case['tx'].hex(),rx=case['rx'].hex(),
                gap=case['gap'],result=result.hex(),fault=fault,status=hex(status),tx_clocks=len(runs[0]))


def run(role):
    rng=random.Random(SEED+role)
    records=[]
    for i,(identifier,address,cases) in enumerate(plan(role,rng)):
        d=LAB/f'{role}-{i}'
        controls=build(d,role,identifier,address)
        row=dict(id=identifier,address=address,hashes={f:sha(d/f) for f in ['boot.bin','config.hpp','serial.ppe']},trials=[])
        for c in cases:
            outcome=trial(role,controls,c)
            print(role,i,outcome,flush=True)
            row['trials'].append(outcome)
        records.append(row)
    (LAB/f'{role}.json').write_text(json.dumps(records,indent=2)+'\n')


if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    sp.run(['sha256sum','-c',OUT/'rtl.sha256'],cwd=ROOT,check=True)
    for role in map(int,sys.argv[1:] or config):run(role)
