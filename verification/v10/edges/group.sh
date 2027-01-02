#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
src=$(realpath "$1")
out=$(realpath -m "$2")
mkdir -p "$out/fixture"
cd "$out/fixture"
python3 -IB "$here/fixture.py" "$src"
python3 -IB "$here/parallel.py" "$PWD" "$out/group"
cd "$out/group"
for task in check reach; do
    sby -f group.sby "$task" > "$task.log" 2>&1 || { tail -22 "$task.log"; exit 1; }
    grep 'DONE (' "$task.log"
done
python3 -IB "$here/witness.py" "$PWD" | tee witness.csv
