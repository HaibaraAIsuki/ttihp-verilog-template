#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Compare the A+B+C tree with a read-only archive of the V9.2 release.
set -euo pipefail
base=8e3a8f66043337175d456f6d170028d4cef9f36b
tests=$(cd "$(dirname "$0")" && pwd)
dut=$(cd "$tests/../.." && pwd)
mkdir "${1:?Give a new output directory}"
out=$(cd "$1" && pwd)
ref="$out/v92"
mkdir "$ref" "$out/mac"
git -C "$dut" archive "$base" | tar -xf - -C "$ref"
cd "$dut"
python3 -IB "$tests/fetch/prove.py" "$dut" "$out/fetch"
cd "$out"
cp "$tests"/mac/equiv.{sv,sby} mac/
cp "$ref/src/mac.v" mac/old.v
cp "$dut/src/mac.v" mac/chip.v
(cd mac && sby -f equiv.sby)
# A and B are also exercised by the CPU program below. Check C directly
# at both rates with two queued frames and a reset during the gap.
cmp "$ref/src/router.v" "$dut/src/router.v"
(
    cd mac
    sed 's/^module mac_stream(/module legacy(/' old.v > legacy.v
    iverilog -g2012 -s gap_tb -o gap.vvp legacy.v chip.v "$tests/mac/gap_tb.sv"
    vvp -N gap.vvp
    mkdir fault
    cp old.v equiv.sv fault/
    # Remove the start of the gap following a raw end marker.
    sed 's/else begin idle<=gap;gap_active<=1;end/else begin idle<=gap;gap_active<=0;end/' chip.v > fault/chip.v
    sed 's/^mode prove$/mode bmc/; s/^depth 5$/depth 10\nexpect fail/' equiv.sby > fault/equiv.sby
    cd fault
    sby -f equiv.sby
    grep -q 'assert' equiv/FAIL
    grep -q 'trace' equiv/FAIL
    echo 'PASS negative control detected missing TX gap'
)
for seed in 930026 930027; do
    python3 -IB "$tests/mmio/cpu_diff.py" --out "cpu-$seed" --seed "$seed" "$ref" "$dut"
done
for probe in issue stalls mutate; do
    args=()
    if [[ "$probe" != issue ]]; then args+=("--$probe"); fi
    python3 -IB "$tests/mmio/mmio.py" --owned "$dut/src/owned.v" --cpu "$dut/src/picorv32.v" --out "$probe" "${args[@]}"
done
echo 'PASS V9.3 A+B+C block checks and negative controls'
