#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
out=runs/engine/stream-spi
mkdir -p "$out"
src=experiments/v3
iverilog -g2012 -I "$src" -s stream_spi_tb -o "$out/sim" "$src/stream_spi_tb.sv" "$src/project.v" "$src/ppe_engine.v"
for mode in 0 1 2 3; do
    for h in 10 50; do
        image="$out/m$mode-h$h.hex"
        python3 -B -m experiments.v3.stream_spi "$mode" "$h" 32 "$image"
        vvp "$out/sim" "+mode=$mode" "+half=$h" +nbytes=32 "+words=$(wc -l < "$image")" \
            "+image=$image" "+seed=$((20261203 + mode + h))"
    done
done
