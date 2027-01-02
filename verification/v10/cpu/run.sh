#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
unset ABC
export PATH="$HOME/opt/oss-cad-suite/bin:$PATH"
here=$(cd "$(dirname "$0")" && pwd)
src=$(realpath "$1")
out=$(realpath -m "$2")
mkdir -p "$(dirname "$out")"
mkdir "$out"
cd "$out"
(cd "$src"; sha256sum src/*.v) > inputs.log
{ yosys -V; sby --version; boolector --version; yosys-abc -c version; iverilog -V 2>&1 | sed -n '1p'; python3 -V; } > versions.txt
cp "$here/"*.sby "$here/"*.sv "$here/"*.vh "$src/src/picorv32.v" .
python3 -IB "$here/generate.py" "$src"
sby -f cpu.sby > cpu.log 2>&1 & mainpid=$!
sby -f transfer.sby > transfer.log 2>&1 & xpid=$!
sby -f progress.sby > progress.log 2>&1 & ppid=$!
sby -f invariants.sby > invariants.log 2>&1
sby -f alignment.sby > alignment.log 2>&1
iverilog -g2012 -s replay -DSIM -DPPE_PORTABLE_RAM -o replay.vvp "$src"/src/*.v replay.sv
vvp -N replay.vvp > replay.log
grep '^PASS all' replay.log
wait "$mainpid"
wait "$xpid"
wait "$ppid"
grep -h 'DONE (' cpu.log alignment.log invariants.log transfer.log progress.log
line=$(grep -n -F 'assert(rddata==2)' cpu.sv | cut -d: -f1)
grep -E "failed assertion .*cpu.sv:${line}[.]" cpu.log
test "$(grep -c 'Reached cover statement in step' alignment.log)" -eq 8
grep 'Reached cover statement in step' cpu.log > reach.log
test "$(wc -l < reach.log)" -eq 51
test "$(grep -c 'Reached cover statement in step' invariants.log)" -eq 6
test "$(grep -c 'Reached cover statement in step' progress.log)" -eq 1
echo 'Checked 51 RVFI goals and 6 structural covers plus the progress witness.'
