"""Build and compare both C+ bootstrap streams with no remote dependencies."""
from pathlib import Path
import argparse,binascii,hashlib,shutil,subprocess as sp,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import assembler
here=Path(__file__).resolve().parent
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--checked', action='store_true', help='Build with the current V10 SDK in build/checked')
args=parser.parse_args()
d=here/'build'
if args.checked:
    d=d/'checked'
d.mkdir(exist_ok=True,parents=True)
# Keep the cycle-exact historical demo reproducible. Resolve both the
# forced include and the local include against the same header.
headers=here if args.checked else here.parent/'experiments/v8/sdk'
if not args.checked:
    digest=hashlib.sha256((headers/'ppe.hpp').read_bytes()).hexdigest()
    if digest!='17a7351ccd9c705343de08fdfc91cacd9b428faab8ca39864a9c079e64fd554a':
        raise SystemExit('Unexpected historical SDK')
shutil.copyfile(here/'demo.cpp',d/'demo.cpp')
prefix='riscv64-unknown-elf-'
words=assembler.assemble((here/'pulse.ppe').read_text(),encoder=assembler.encode_v6,limit=256)
crc=binascii.crc_hqx(b''.join(w.to_bytes(2,'big') for w in words),65535)
(d/'pulse.hpp').write_text('constexpr ppe::u16 words[]={'+','.join(map(str,words))+'};\n'
                            +f'constexpr ppe::Image pulse={{words,{len(words)},{crc}}};\n')
sp.run([prefix+'gcc','-march=rv32i','-mabi=ilp32','-c',here/'crt.S','-o',d/'crt.o'],check=True)
for speed in (10,100):
    sp.run([prefix+'g++','-march=rv32i','-mabi=ilp32','-Os','-ffreestanding','-nostdlib',
            '-fno-exceptions','-fno-rtti','-msmall-data-limit=0','-Wall','-Wextra','-Werror',
            '-DHARTS=1','-DLANES=4',f'-DFAST={int(speed==100)}','-I',headers,'-I',here,
            '-include',headers/'ppe.hpp','-include',d/'pulse.hpp',
            '-T',here/'rv.ld',d/'crt.o',d/'demo.cpp','-o',d/f'{speed}.elf'],check=True)
    sp.run([prefix+'objcopy','-O','binary',d/f'{speed}.elf',d/f'{speed}.bin'],check=True)
    image=(d/f'{speed}.bin').read_bytes().ljust(4096,b'\xa5')
    payload=b''.join(image[i:i+4][::-1] for i in range(0,4096,4))
    crc=binascii.crc_hqx(payload,65535)
    wire=''.join(f'8{c}\n' for c in payload.hex())+''.join(f'9{c}\n' for c in f'{crc:04x}')
    (d/f'{speed}.hex').write_text(wire)
    if args.checked:
        print('V10 checked SDK',speed,d/f'{speed}.hex')
        continue
    if wire!=(here.parent/'test'/f'{speed}.hex').read_text():
        raise SystemExit(f'{speed} image differs from frozen fixture. Inspect sdk/build before updating.')
    print('PASS',speed,'firmware and boot CRC exactly reproduced')
