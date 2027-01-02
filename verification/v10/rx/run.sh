#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
src="$(realpath "$1")/src/mac.v"
out="$(realpath -m "$2")"
kit="$(cd "$(dirname "$0")" && pwd)"
export PATH="$HOME/opt/oss-cad-suite/bin:$PATH"
unset ABC
mkdir -p "$out"
cd "$out"
cp "$kit/checksum.vh" "$kit/rx.vh" "$kit/tx_fcs.vh" "$kit/rx.sby" .
cp "$src" mac.v
echo '996c05f03052e8b3a94962ac0b7af50cab3bbf0379fe6c3cd7fbac3e42f45df8  mac.v' | sha256sum -c -
{ yosys -V; sby --version; boolector --version; iverilog -V 2>&1 | head -1 || true; python3 --version; } | tee versions.txt
sed '/^endmodule/i`include "checksum.vh"\n`include "rx.vh"\n`include "tx_fcs.vh"' mac.v >rx_observed.v
sby -f rx.sby prove cover | tee rx.log
grep -q '^PASS' rx_prove/status
grep -q '^PASS' rx_cover/status
cp "$kit/loop.vh" "$kit/loop.sby" .
sed '/^endmodule/i`include "loop.vh"' mac.v >loop.v
sby -f loop.sby bmc cover | tee loop.log
grep -q '^PASS' loop_bmc/status
grep -q '^PASS' loop_cover/status
cp "$kit/test_mac.sv" "$kit/vectors.py" .
python3 -IB vectors.py | tee cases.log
iverilog -g2012 -s tb -o test_mac.vvp mac.v test_mac.sv
vvp test_mac.vvp | tee simulation.log
grep -q '^PASS all 62 directed cases' simulation.log
# Sensitivity tests only. Never write to the input tree.
sed 's/framed \&\& length\[3\] \&\&/framed \&\& length>=9 \&\&/' mac.v >wrong_prefix.v
sed 's/~tx_crc\[3:0\]/tx_crc[3:0]/' mac.v >wrong_fcs.v
check_known_error() {
    local sample="$1" index="$2"
    iverilog -g2012 -s tb -o "$sample.vvp" "$sample.v" test_mac.sv
    if vvp "$sample.vvp" >"$sample.log" 2>&1; then
        echo "Failed to detect mutation $sample"; exit 1
    fi
    grep -q "FATAL: .*case=$index edge=" "$sample.log"
    echo "Detected $sample in case $index"
}
check_known_error wrong_prefix 16
check_known_error wrong_fcs 32
rm -f vectors.txt
