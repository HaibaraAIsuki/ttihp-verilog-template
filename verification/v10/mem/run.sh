#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
export PATH="$HOME/opt/oss-cad-suite/bin:$PATH"
unset ABC
src=$(realpath "${1:?frozen source directory}")
out=$(realpath -m "${2:?new output directory}")
here=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$out"
cd "$out"
cp "$src/src/"{owned,picorv32,ppe_engine}.v "$here/"{extract.py,check.vh,memory.sby,ppe.sby,ppe_mem.sv,negative.sby} .
sha256sum *.py *.v *.sv *.vh *.sby >inputs.sha256
{ yosys -V; sby --version; boolector --version; } >versions.txt
models=${SRAM_MODELS:-"${PDK_ROOT:-/nonexistent}/${PDK:-ihp-sg13cmos5l}/libs.ref/sg13cmos5l_sram/verilog"}
tasks=(portable cover cpu example)
if [[ -d "$models" ]]; then
    python3 -IB extract.py "$models" >>inputs.sha256
    tasks+=(macro cpu_macro)
else
    echo 'SKIP vendor model proof, supply SRAM_MODELS for IHP functional SRAM Verilog' | tee skip.log
    python3 -IB extract.py
fi
sby -f memory.sby "${tasks[@]}" | tee memory.log
if [[ -f models.v ]]; then
    sby -f ppe.sby | tee ppe.log
fi
# Negative control. Disconnect byte lane 1 of the scratch write strobe.
sed "s/d,strb,buf0,sidx,sview/d,(strb \& 4'hd),buf0,sidx,sview/" unit.sv >mutated.sv
if cmp -s mutated.sv unit.sv; then exit 1; fi
sby -f negative.sby | tee negative.log
grep -q 'Assert failed in unit' negative.log
echo 'PASS detected a disconnected scratch byte strobe'
