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
{ yosys -V; sby --version; boolector --version; } > versions.txt
cp "$here/"*.sby "$here/"*.vh .
python3 -IB "$here/gen.py" "$src"
for task in history register; do
   sby -f "$task.sby" > "$task.log" 2>&1
   grep 'DONE (' "$task.log"
   test "$(grep -c 'Reached cover statement in step' "$task.log")" -eq 3
done
