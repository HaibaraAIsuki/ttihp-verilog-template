#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Compile V10 SDK clients and run the real controller against portable RAM."""
from binascii import crc_hqx
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
TEST = ROOT/'test'
sys.path.insert(0, str(TEST))
import peer


def check(out):
    sdk = out/'sdk'
    sdk.mkdir()
    for name in ('ppe.hpp', 'crt.S', 'rv.ld', 'firmware.py', 'demo.cpp', 'pulse.ppe', 'assembler.py'):
        shutil.copyfile(ROOT/'sdk'/name, sdk/name)
    rtl = [ROOT/'src'/name for name in (TEST/'sources.txt').read_text().splitlines()]

    def run(*cmd):
        subprocess.run(cmd, cwd=out, check=True)

    def compile_top(name, bench):
        run('iverilog', '-g2012', '-DPPE_PORTABLE_RAM', '-DSIM', '-s', name,
            '-o', name+'.vvp', *rtl, bench)

    prefix = 'riscv64-unknown-elf-'
    flags = ['-march=rv32i', '-mabi=ilp32']
    run(prefix+'gcc', *flags, '-c', sdk/'crt.S', '-o', 'crt.o')
    run(prefix+'g++', *flags, '-Os', '-ffreestanding', '-nostdlib', '-fno-exceptions',
        '-fno-rtti', '-msmall-data-limit=0', '-Wall', '-Wextra', '-Werror',
        '-DHARTS=1', '-DLANES=4', '-I', sdk, '-T', sdk/'rv.ld', 'crt.o',
        HERE/'client.cpp', '-o', 'client.elf')
    run(prefix+'objcopy', '-O', 'binary', 'client.elf', 'client.bin')
    binary = (out/'client.bin').read_bytes()
    assert 0 < len(binary) <= 3584
    padded = binary.ljust(4096, b'\xa5')
    words = b''.join(padded[i:i+4][::-1] for i in range(0,4096,4))
    crc = crc_hqx(words, 65535)
    (out/'client.hex').write_text(''.join(f'8{c}\n' for c in words.hex()) +
                                  ''.join(f'9{c}\n' for c in f'{crc:04x}'))
    compile_top('client', HERE/'client.sv')
    run('vvp', '-N', 'client.vvp')
    run(sys.executable, '-IB', sdk/'firmware.py', '--checked')
    compile_top('unified_check', TEST/'check.sv')
    fixtures = json.loads((TEST/'fixtures.json').read_bytes())
    for speed in (10, 100):
        name = f'{speed}.hex'
        shutil.copyfile(sdk/'build/checked'/name, out/name)
        fixture = fixtures[str(speed)]
        model = peer.make(speed, True)
        run('vvp', '-N', 'unified_check.vvp', f'+case={speed}')
        actual = peer.inspect(speed, model, True)
        assert all(actual[k] == fixture[k] for k in actual)
        assert sha256((out/f'{speed}.trace').read_bytes()).hexdigest() == fixture['trace']
        print('PASS checked SDK', speed, 'MAC trace', actual['edges'], flush=True)


if __name__ == '__main__':
    if not __debug__:
        sys.exit('Enable assertions.')
    import os
    with tempfile.TemporaryDirectory() as folder:
        # The existing peer generator and reader use relative trace filenames.
        original = Path.cwd()
        try:
            os.chdir(folder)
            check(Path(folder))
        finally:
            os.chdir(original)
