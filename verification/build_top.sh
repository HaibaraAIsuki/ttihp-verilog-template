#!/usr/bin/env bash
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
out=$(realpath -m "${1:-"$root/runs/verification/top"}")
rtl=${2:-"$root/src/ppe_engine.v"}
wrapper=${3:-"$root/src/project.v"}
extra=()
if grep -q PPE_PORTABLE_RAM "$rtl"; then
    extra+=(-DPPE_PORTABLE_RAM)
    if grep -q 'ppe_sample_filter [a-zA-Z_]' "$rtl"; then
        extra+=("$root/experiments/filter/ppe_sample_filter.v")
    fi
fi
mkdir -p "$out"
top=tt_um_haibara_ppe1
verilator --cc --top-module "$top" --Mdir "$out/obj" -CFLAGS '-fPIC' "$wrapper" "$rtl" "${extra[@]}"
make -s -C "$out/obj" -f "V$top.mk" -j4 "V${top}__ALL.a"
vroot=$(verilator --getenv VERILATOR_ROOT)
c++ -O2 -fPIC -shared -pthread -std=c++17 -I"$out/obj" -I"$vroot/include" -I"$vroot/include/vltstd" \
    "$root/verification/top_bridge.cpp" "$out/obj/V${top}__ALL.a" \
    "$vroot/include/verilated.cpp" "$vroot/include/verilated_threads.cpp" -o "$out/top.so"
echo "$out/top.so"
