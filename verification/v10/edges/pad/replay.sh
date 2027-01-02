#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Usage: bash replay.sh SOURCE_TREE NEW_DIRECTORY [GATE_NETLIST PDK_DIRECTORY]
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
source_tree=$(realpath "$1")
out=$(realpath -m "$2")
if [[ $# -eq 4 ]]; then
    netlist=$(realpath "$3")
    pdk=$(realpath "$4")
fi
mkdir -p "$(dirname "$out")"
mkdir "$out"
cd "$out"
riscv64-unknown-elf-gcc -march=rv32i -mabi=ilp32 -Os -ffreestanding -nostdlib -msmall-data-limit=0 \
   -T "$source_tree/sdk/rv.ld" "$source_tree/sdk/crt.S" "$here/demo.c" -o demo.elf
riscv64-unknown-elf-objcopy -O binary demo.elf demo.bin
python3 -IB - <<'PY'
import binascii,pathlib
assert binascii.crc_hqx(bytes.fromhex('211121000000'),65535)==37193
b=pathlib.Path('demo.bin').read_bytes()
assert len(b)<=3584
b=b.ljust(4096,b'\xa5')
data=b''.join(b[i:i+4][::-1] for i in range(0,4096,4))
crc=binascii.crc_hqx(data,65535)
pathlib.Path("boot.hex").write_text(''.join('8'+n+'\n' for n in data.hex())+''.join('9'+n+'\n' for n in f'{crc:04x}'))
print(f'RV32I CRC 0x{crc:04x}')
PY
if [[ $# -eq 4 ]]; then
    libs="$pdk/libs.ref"
    std="$libs/sg13cmos5l_stdcell/verilog"
    ram="$libs/sg13cmos5l_sram/verilog"
    src=(-DGL_TEST -DFUNCTIONAL -DSIM "$std"/sg13cmos5l_{udp,stdcell}.v
         "$ram"/RM_IHPSG13_1P_{core_behavioral,256x16_c2,512x32_c2,1024x32_c2}_bm_bist.v "$netlist")
else
    src=(-DSIM -DPPE_PORTABLE_RAM "$source_tree"/src/*.v)
fi
iverilog -g2012 -s tb -o sim.vvp "${src[@]}" "$here/tb.sv" 2>build.log
vvp -N sim.vvp | tee replay.log
grep -q '^PASS confirmed four held' replay.log
