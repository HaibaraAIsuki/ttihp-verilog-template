#!/usr/bin/env bash
# Use the 4-state standard-cell, UDP and SRAM simulation models from the PDK.
set -euo pipefail
if [ "$#" -lt 4 ]; then
    echo "Usage: bash verification/replay_netlist.sh NETLIST PDK_PROCESS_DIR SRAM_MODEL_DIR TRACE_DIR"
    exit 2
fi
root=$(cd "$(dirname "$0")/.." && pwd)
netlist=$(realpath "$1"); pdk=$(realpath "$2"); memory=$(realpath "$3"); out=$(realpath "$4")
c=sg13cmos5l
iverilog -g2012 -DFUNCTIONAL -DSIM -s ppe_pin_replay -o "$out/replay.vvp" \
    "$memory/RM_IHPSG13_1P_256x16_c2_bm_bist.v" "$memory/RM_IHPSG13_1P_core_behavioral_bm_bist.v" \
    "$pdk/libs.ref/${c}_io/verilog/${c}_io.v" "$pdk/libs.ref/${c}_stdcell/verilog/${c}_udp.v" \
    "$pdk/libs.ref/${c}_stdcell/verilog/${c}_stdcell.v" "$netlist" "$root/verification/gl_replay_tb.sv"
printf 'Post-route simulation netlist and stimulus SHA-256\n'
sha256sum "$netlist" "$out"/*.trace
for trace in "$out"/*.trace; do
    printf 'Replaying %s\n' "$trace"
    vvp "$out/replay.vvp" "+TRACE=$trace"
done
