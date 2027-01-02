#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Run inside a generated results directory containing transactions.h.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
src=$(realpath "$1")
riscv64-unknown-elf-gcc -march=rv32i -mabi=ilp32 -Os -ffreestanding -nostdlib -msmall-data-limit=0 -I. -T "$src/sdk/rv.ld" "$src/sdk/crt.S" "$here/client.c" -o test.elf
riscv64-unknown-elf-objcopy -O binary test.elf test.bin
python3 -IB - <<'PY'
import pathlib, binascii
b=pathlib.Path("test.bin").read_bytes()
assert len(b)<=3584
b=b.ljust(4096,b'\xa5')
d=b''.join(b[i:i+4][::-1] for i in range(0,4096,4))
crc=binascii.crc_hqx(d,0xffff)
pathlib.Path("boot.hex").write_text(''.join(f'8{i}\n' for i in d.hex())+''.join(f'9{i}\n' for i in f'{crc:04x}'))
PY
if [[ $# -eq 3 ]]; then
  std="$3/libs.ref/sg13cmos5l_stdcell/verilog"
  ram="$3/libs.ref/sg13cmos5l_sram/verilog"
  files=(-DGL_TEST -DFUNCTIONAL -DSIM "$std"/sg13cmos5l_{udp,stdcell}.v
         "$ram"/RM_IHPSG13_1P_{core_behavioral,256x16_c2,512x32_c2,1024x32_c2}_bm_bist.v "$2")
  mode=gl
else
  files=(-DSIM -DPPE_PORTABLE_RAM "$src"/src/*.v)
  mode=rtl
fi
iverilog -g2012 -s test -o "$mode.vvp" "${files[@]}" "$here/tb.sv" 2>"$mode.build.log"
vvp -N "$mode.vvp" | tee "$mode.log"
grep -q '^PASS both FAIL and END cases' "$mode.log"
