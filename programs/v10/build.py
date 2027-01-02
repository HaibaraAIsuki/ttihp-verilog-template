# SPDX-License-Identifier: Apache-2.0
"""Build serial, interleaved and unrolled loaders with the same PPE images and routes."""
import argparse
import binascii
import hashlib
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
SDK = HERE.parents[1] / 'sdk'
sys.path.insert(0, str(SDK))
import assembler


def crc(words):
    return binascii.crc_hqx(b''.join(w.to_bytes(2, 'big') for w in words), 65535)


def image(fast=False):
    code = assembler.assemble((HERE/('spi_fast.ppe' if fast else 'spi_read.ppe')).read_text(),
                              encoder=assembler.encode_b601, limit=128)
    table = [int(w, 16) for w in (HERE/'rom.hex').read_text().split()]
    assert len(code) == (99 if fast else 97) and len(table) == 128
    if not all(256 <= w <= 511 for w in table):
        raise ValueError("This ROM requires valid=1 and an 8-bit value at every address")
    return assembler.b601_image(code, table), (len(code) - 1) << 8


def build(folder, mode):
    assert mode in ('serial', 'interleaved', 'unrolled', 'fast', 'pair')
    pair = mode == 'pair'
    serial = mode == 'serial'
    folder.mkdir(parents=True, exist_ok=True)
    words, window = image(mode in ("fast", "pair"))
    routes = [(i//4)*3+i%4 if i%4 < 3 else 0 for i in range(16)]
    for lane in range(4):
        routes[lane+12] |= 256 + ((4*lane+3) << 4)
    kind = 'unsigned short' if serial else 'unsigned'
    items = words if serial else [0x20000 | w for w in words]
    (folder/'tables.h').write_text(
        f'#define CRC16 {crc(words)}u\n#define WINDOW {window}u\n'
        'static const unsigned short routes[] = {' + ','.join(map(str, routes)) + '};\n'
        'static const ' + kind + ' image[] = {' + ','.join(map(str, items)) + '};\n')
    if pair:
        plain = assembler.assemble((HERE/'spi_standard.ppe').read_text(),
                                   encoder=assembler.encode_v9, limit=256)
        assert len(plain) == 118
        with (folder/'tables.h').open('a') as f:
            f.write(f'#define CRC_SOFT {crc(plain)}u\n'
                    'static const unsigned plain[] = {' +
                    ','.join(str(0x20000 | w) for w in plain) + '};\n')
        (folder/'ordinary.hex').write_text(''.join(f'{w:04x}\n' for w in plain))
    cc = 'riscv64-unknown-elf-'
    flags = ['-march=rv32i', '-mabi=ilp32', '-Os', '-ffreestanding', '-nostdlib',
             '-msmall-data-limit=0', '-I', folder, '-T', SDK/'rv.ld']
    if pair:
        flags.append('-DCONTROL_PAIR')
    elif serial:
        flags.append('-DSERIAL')
    elif mode in ('unrolled', 'fast'):
        flags.append('-DUNROLL')
    elf, raw = folder/'host.elf', folder/'host.bin'
    subprocess.run([cc+'gcc', *flags, SDK/'crt.S', HERE/'loader.c', '-o', elf], check=True)
    subprocess.run([cc+'objcopy', '-O', 'binary', elf, raw], check=True)
    data = raw.read_bytes()
    assert len(data) <= 3584
    padded = data.ljust(4096, b'\xa5')
    payload = b''.join(padded[i:i+4][::-1] for i in range(0, 4096, 4))
    check = binascii.crc_hqx(payload, 65535)
    wire = bytes([128+int(c, 16) for c in payload.hex()] +
                 [144+int(c, 16) for c in f'{check:04x}'])
    (folder/('enh2.boot' if pair else 'enh4.boot')).write_bytes(wire)
    (folder/'private.hex').write_text(''.join(f'{w:04x}\n' for w in words))
    return dict(host_bytes=len(data), boot_sha256=hashlib.sha256(wire).hexdigest(),
                boot_symbols=len(wire), host_crc=f'{check:04x}', ppe_crc=f'{crc(words):04x}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--with-pair', action='store_true', help='also build the 2+2 benchmark')
    args = parser.parse_args()
    root = args.output.resolve()
    result = {k: build(root/k, k) for k in ('serial', 'interleaved', 'unrolled', 'fast')}
    if args.with_pair:
        result['pair'] = build(root/'pair', 'pair')
    (root/'images.json').write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(result))
