"""Compile a V9 bundle into an RV32I program and the corresponding public UI sequence."""
from pathlib import Path
import sys, binascii, subprocess as sp
here = Path(__file__).resolve().parent
sdk = here.parent / "sdk"
# Preserve cycle-exact V9 images with the original Engine helper.
fixture_headers = here.parent / "experiments/v8/sdk"
sys.path.insert(0, str(sdk))
from assembler import assemble, encode_v9

def build(name, programs, client):
    folder = here / 'build' / name
    folder.mkdir(parents=True, exist_ok=True)
    text = '#include "ppe.hpp"\nusing namespace ppe;\n'
    for symbol, source in programs.items():
        words = assemble(source, encoder=encode_v9, limit=256)
        crc = binascii.crc_hqx(b''.join(i.to_bytes(2, 'big') for i in words), 65535)
        text += f'constexpr u16 w_{symbol}[]={{' + ','.join(map(str,words)) + '};\n'
        text += f'constexpr Image {symbol}={{w_{symbol},{len(words)},{crc}}};\n'
        print(symbol, len(words), 'words')
    (folder/'client.cpp').write_text(text+client)
    gcc = 'riscv64-unknown-elf-'
    flags = ['-march=rv32i','-mabi=ilp32']
    sp.run([gcc+'gcc',*flags,'-c',sdk/'crt.S','-o',folder/'crt.o'],check=True)
    sp.run([gcc+'g++',*flags,'-Os','-ffreestanding','-nostdlib','-fno-exceptions','-fno-rtti',
            '-msmall-data-limit=0','-Wall','-Wextra','-Werror','-DHARTS=1','-DLANES=4',
            '-I',fixture_headers,'-I',sdk,'-T',sdk/'rv.ld',folder/'crt.o',folder/'client.cpp','-o',folder/'image.elf'],check=True)
    sp.run([gcc+'objcopy','-O','binary',folder/'image.elf',folder/'image.bin'],check=True)
    raw = (folder/'image.bin').read_bytes()
    print(name,len(raw),'bytes')
    assert len(raw)<=3584
    data = raw.ljust(4096,b'\xa5')
    wire = b''.join(data[i:i+4][::-1] for i in range(0,4096,4))
    crc = binascii.crc_hqx(wire, 65535)
    ui = [128+int(c,16) for c in wire.hex()]+[144+int(c,16) for c in f'{crc:04x}']
    (folder/'boot.hex').write_text(''.join(f'{v:02x}\n' for v in ui))
    return ui

if __name__=='__main__':
    build('sync', {'pulse':'DRIVE 1,1,1\nDELAY 12\nEND'}, (here/'sync.cpp').read_text())
