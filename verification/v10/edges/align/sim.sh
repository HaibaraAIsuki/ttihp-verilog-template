#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
export PATH="$HOME/opt/oss-cad-suite/bin:$PATH"
here=$(cd "$(dirname "$0")" && pwd)
bundle=$(realpath "$1")
cd "$2"
for n in 0 1 2 3; do
    riscv64-unknown-elf-gcc -nostdlib -march=rv32i -mabi=ilp32 -Wl,-Ttext=0 -DMODE=$n "$here/demo.S" -o "$n.elf"
    riscv64-unknown-elf-objcopy -O binary "$n.elf" "$n.bin"
    riscv64-unknown-elf-objdump -d "$n.elf" > "$n.asm"
done
python3 -IB - <<'PY'
from pathlib import Path
from binascii import crc_hqx
with Path('demo.hex').open('w') as fw:
    for case in range(4):
        raw=Path(str(case)+'.bin').read_bytes().ljust(4096,b'\xa5')
        assert len(raw)==4096
        image=b''.join(raw[i:i+4][::-1] for i in range(0,4096,4))
        crc=crc_hqx(image,65535)
        fw.writelines(f'8{x}\n' for x in image.hex())
        fw.writelines(f'9{x}\n' for x in f'{crc:04x}')
PY
iverilog -g2012 -s demo -DPPE_PORTABLE_RAM -DSIM -o candidate.vvp "$bundle"/src/*.v "$here/demo.sv"
vvp -N candidate.vvp | tee sim.log
grep -q 'PASS all four' sim.log
