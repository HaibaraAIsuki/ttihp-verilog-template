#!/usr/bin/env bash
# Usage: check_reset_image.sh NETLIST PDK_DIRECTORY OUTPUT_DIRECTORY [ICARUS_BIN_DIR]
set -eu
root=$(cd "$(dirname "$0")/.." && pwd)
net=$(realpath "$1"); pdk=$(realpath "$2"); out=$(realpath -m "$3"); bins=${4:-}
mkdir -p "$out"
if [[ -n "$bins" ]]; then iv="$bins/iverilog"; vvp="$bins/vvp"; else iv=iverilog; vvp=vvp; fi
lib="$pdk/libs.ref/sg13cmos5l_stdcell/verilog"
"$iv" -g2012 -DFUNCTIONAL -DSIM -s reset_image_tb -o "$out/check.vvp" \
    "$root"/test/sram_model/*.v "$lib/sg13cmos5l_udp.v" "$lib/sg13cmos5l_stdcell.v" \
    "$net" "$root/verification/reset_image_tb.sv"
sha256sum "$net"
"$vvp" "$out/check.vvp"
