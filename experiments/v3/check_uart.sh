#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
out=runs/engine/stream-uart
mkdir -p "$out"
rtl=experiments/v3
iverilog -g2012 -I "$rtl" -s stream_uart_tb -o "$out/sim" "$rtl/stream_uart_tb.sv" "$rtl/project.v" "$rtl/ppe_engine.v"
for bit in 32 434; do
    for mode in uart_tx uart_rx; do
        python3 -B -m experiments.v3.firmware "$mode" --bit-clocks "$bit" -o "$out/$mode.hex"
        # The testbench intentionally loads exactly 11 words over public pins.
        test "$(wc -l < "$out/$mode.hex")" -eq 11
    done
    for pct in 98 100 102; do
        period=$((bit * 20 * pct / 100))
        frames=64; if [ "$bit" -gt 100 ]; then frames=20; fi
        vvp "$out/sim" "+tx=$out/uart_tx.hex" "+rx=$out/uart_rx.hex" \
            "+bitclocks=$bit" "+period=$period" "+count=$frames" "+seed=$((1203 + pct))"
    done
done
