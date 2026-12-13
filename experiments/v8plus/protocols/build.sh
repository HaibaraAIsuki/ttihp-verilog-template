#!/usr/bin/env bash
# Build an isolated C+ public-pin simulation library. The V8 SDK inputs are read only.
set -euo pipefail
cd "$(dirname "$0")/../../.."
p=experiments/v8plus/protocols
d=runs/v8plus/protocols/cplus
mkdir -p "$d"
top=tt_um_haibara_ppe1_cplus
sources=(src/tt_um_haibara_ppe1_cplus.v src/ppe_engine.v src/ppe_sample_filter.v src/sram_bb.v src/bb10.v src/bb9.v src/picorv32.v src/owned.v src/stream.v src/router.v src/mac.v)
sha256sum "${sources[@]}" "$p"/bridge.cpp > "$d"/rtl.sha256
verilator -Wno-fatal -DPPE_PORTABLE_RAM --cc --top-module "$top" --Mdir "$d/obj" -CFLAGS '-fPIC' "${sources[@]}"
make -s -C "$d/obj" -f "V$top.mk" -j2 "V${top}__ALL.a"
vroot=$(verilator --getenv VERILATOR_ROOT)
g++ -O2 -fPIC -shared -pthread -std=c++17 -I"$d/obj" -I"$vroot/include" -I"$vroot/include/vltstd" \
 "$p/bridge.cpp" "$d/obj/V${top}__ALL.a" "$vroot/include/verilated.cpp" "$vroot/include/verilated_threads.cpp" -o "$d/cplus.so"
sha256sum -c "$d"/rtl.sha256
