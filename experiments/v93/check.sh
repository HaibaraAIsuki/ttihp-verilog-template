#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Compare the current combined tree with a read-only archive of the V9.2 release.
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
bash "$tests/router/sim.sh" "$ref/src/router.v" "$dut/src/router.v" sim
python3 -IB "$tests/router/check.py" "$ref/src/router.v" "$dut/src/router.v" proof
python3 -IB "$tests/router/check.py" "$ref/src/router.v" "$dut/src/router.v" wrong_lane --mutant
for seed in 930026 930027; do
    python3 -IB "$tests/mmio/cpu_diff.py" --out "cpu-$seed" --seed "$seed" "$ref" "$dut"
done
for probe in issue stalls mutate; do
    args=()
    if [[ "$probe" != issue ]]; then args+=("--$probe"); fi
    python3 -IB "$tests/mmio/mmio.py" --owned "$dut/src/owned.v" --cpu "$dut/src/picorv32.v" --out "$probe" "${args[@]}"
done
echo 'PASS V9.3 combined block checks and negative controls'
