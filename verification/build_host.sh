#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
out=$(realpath -m "${1:-$root/runs/hostlab}")
engine=$(realpath "${PPE_ENGINE:-$root/src/ppe_engine.v}")
mkdir -p "$out"
V=Vtt_um_haibara_ppe1
verilator --cc --top-module tt_um_haibara_ppe1 --Mdir "$out/obj" -CFLAGS '-fPIC' -DPPE_PORTABLE_RAM \
    "$root/src/project.v" "$engine" "$root/src/ppe_sample_filter.v"
make -s -C "$out/obj" -f "$V.mk" -j4 "${V}__ALL.a"
vr=$(verilator --getenv VERILATOR_ROOT)
c++ -O2 -fPIC -shared -pthread -std=c++17 -I"$out/obj" -I"$vr/include" -I"$vr/include/vltstd" \
    "$root/verification/host_bridge.cpp" "$out/obj/${V}__ALL.a" "$vr/include/verilated.cpp" \
    "$vr/include/verilated_threads.cpp" -o "$out/host.so"
sha256sum "$root/src/project.v" "$engine" "$root/src/ppe_sample_filter.v" > "$out/input-sha256.txt"
