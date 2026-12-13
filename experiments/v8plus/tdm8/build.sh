#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../../.."
d=runs/v8plus/tdm8
mkdir -p "$d"
top=tt_um_haibara_ppe1_cplus
pins=runs/v8plus/physical/cross01
sources=("$pins/$top.v" "$pins/owned.v" experiments/v8plus/{pins/router.v,stream/stream.v} runs/v8/cpu/picorv32.v src/ppe_engine.v src/ppe_sample_filter.v)
bridge=experiments/v8plus/protocols/bridge.cpp
sha256sum "${sources[@]}" "$bridge" >"$d/rtl.sha256"
verilator -Wno-fatal -DPPE_PORTABLE_RAM --cc --top-module "$top" --Mdir "$d/obj" -CFLAGS '-fPIC' "${sources[@]}"
make -s -C "$d/obj" -f "V$top.mk" -j3 "V${top}__ALL.a"
vroot=$(verilator --getenv VERILATOR_ROOT)
c++ -O2 -fPIC -shared -pthread -std=c++17 -I"$d/obj" -I"$vroot/include" -I"$vroot/include/vltstd" \
 "$bridge" "$d/obj/V${top}__ALL.a" "$vroot/include/verilated.cpp" "$vroot/include/verilated_threads.cpp" -o "$d/tdm8.so"
sha256sum -c "$d/rtl.sha256"
