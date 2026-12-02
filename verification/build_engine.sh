#!/usr/bin/env bash
# Run from any directory. Output defaults to ignored runs/verification.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
out=$(realpath -m "${1:-"$root/runs/verification"}")
rtl=${2:-"$root/src/ppe_engine.v"}
extra=()
if grep -q PPE_PORTABLE_RAM "$rtl"; then
    extra+=(-DPPE_PORTABLE_RAM)
    if grep -q 'ppe_sample_filter [a-zA-Z_]' "$rtl"; then
        extra+=("$root/experiments/filter/ppe_sample_filter.v")
    fi
fi
mkdir -p "$out"
verilator --cc --top-module ppe_engine --Mdir "$out/obj" -CFLAGS '-fPIC' "$rtl" "${extra[@]}"
make -s -C "$out/obj" -f Vppe_engine.mk -j4 Vppe_engine__ALL.a
verilator_root=$(verilator --getenv VERILATOR_ROOT)
fifo_flag=
if grep -q fifo_status "$out/obj/Vppe_engine.h"; then fifo_flag=-DPPE_HAS_FIFO; fi
c++ $fifo_flag -O2 -fPIC -shared -pthread -std=c++17 -I"$out/obj" -I"$verilator_root/include" \
    -I"$verilator_root/include/vltstd" "$root/verification/engine_bridge.cpp" \
    "$out/obj/Vppe_engine__ALL.a" "$verilator_root/include/verilated.cpp" \
    "$verilator_root/include/verilated_threads.cpp" -o "$out/engine.so"
echo "$out/engine.so"
