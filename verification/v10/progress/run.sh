#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
unset ABC
export PATH="$HOME/opt/oss-cad-suite/bin:$PATH"
here=$(cd "$(dirname "$0")" && pwd)
root=$(realpath "$1")
src=$(realpath "$3")
mkdir -p "$2"; cd "$2"
cp "$here"/{rank.sby,cycle.sby,cycle.sv,cycle.vh} "$root"/src/{ppe_engine.v,ppe_sample_filter.v} .
cat "$src/refs/engine.vh" "$here/rank.vh" >forward_properties.vh
sby -f rank.sby >rank.log 2>&1 || { tail -15 rank.log; exit 1; }
sby -f cycle.sby >cycle.log 2>&1 || { tail -15 cycle.log; exit 1; }
grep 'DONE (' rank.log cycle.log
