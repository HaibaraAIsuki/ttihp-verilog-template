#!/usr/bin/env bash
set -euo pipefail
unset ABC
export PATH="$HOME/opt/oss-cad-suite/bin:$PATH"
here=$(cd "$(dirname "$0")" && pwd)
src=$(realpath "$1")
mkdir -p "$2"; cd "$2"
python3 -IB "$here/prepare.py" "$src"
sby -f top.sby "${@:3}" >top.log 2>&1 || { tail -32 top.log; exit 1; }
grep -E 'DONE|successful proof' top.log
