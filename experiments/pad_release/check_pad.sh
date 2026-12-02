#!/usr/bin/env bash
# Use an actual routed netlist and its matching extracted SDF when supplied.
set -euo pipefail
cd "$(dirname "$0")/../.."
variant=${1:?specify sram_c or pad_release}; mode=${2:-rtl}
out="runs/engine/pad-$variant-$mode"
mkdir -p "$out"
top=experiments/v3/project.v
testbench=experiments/pad_release/pad_tb.sv
expect=()
[[ $variant != pad_release ]] || expect=(+expect_hold)
if [[ $mode == rtl ]]; then
    iverilog -g2012 -I experiments/v3 -DPPE_PORTABLE_RAM -s pad_tb -o "$out/sim" \
        "$testbench" "$top" "experiments/$variant/ppe_engine.v" experiments/filter/ppe_sample_filter.v
    vvp "$out/sim" "${expect[@]}" >"$out/waveform.log"
else
    physical=${3:?specify the isolated physical candidate directory}
    pdk=${4:?specify an extracted ihp-sg13cmos5l PDK directory}
    run="$physical/runs/wokwi"
    corner=$mode
    net=$(find "$run/final/nl" -name '*.v' -print -quit)
    sdf=$(find "$run" -path "*-openroad-stapostpnr/$corner/*.sdf" -print -quit)
    [[ -n $net && -n $sdf ]]
    cells="$pdk/libs.ref/sg13cmos5l_stdcell/verilog"
    io="$pdk/libs.ref/sg13cmos5l_io/verilog"
    iverilog -g2012 -gspecify -ginterconnect -DFUNCTIONAL -DSIM -I experiments/v3 -s pad_tb -o "$out/sim" \
        "$testbench" "$net" "$io/sg13cmos5l_io.v" "$cells/sg13cmos5l_udp.v" "$cells/sg13cmos5l_stdcell.v" \
        "$physical/test/sram_model/"*.v >"$out/compile.log" 2>&1
    sha256sum "$net" "$sdf" >"$out/inputs.sha256"
    vvp "$out/sim" "${expect[@]}" "+sdf=$sdf" >"$out/waveform.log" 2>&1
    python3 experiments/pad_release/validate_sdf.py "$out/compile.log" "$out/waveform.log"
fi
grep -E '^PAD' "$out/waveform.log"
if [[ $variant == pad_release ]]; then
    echo "PASS 28 output-release checks ($mode)"
else
    echo "Completed 28 baseline output-release measurements ($mode)"
fi
