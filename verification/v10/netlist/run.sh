#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Use fresh output. Inputs are directories from the same LibreLane run.
set -euo pipefail
test "$#" = 4 || { echo 'usage: run.sh SYNTHESIS FLOORPLAN FINAL OUTPUT' >&2; exit 1; }
here=$(cd "$(dirname "$0")" && pwd)
out=$(realpath -m "$4")
libs="${PDK_ROOT:?set PDK_ROOT to the pinned IHP version directory}/ihp-sg13cmos5l/libs.ref"
mkdir "$out"
python3 -IB "$here/capture.py" "$1" "$PDK_ROOT" "$out/capture"
python3 -IB "$here/cells.py" "$out/capture" "$libs" "$out/capture/cells"
python3 -IB "$here/equiv4.py" "$2" "$3" "$out/physical.json" --models "$libs" --write
python3 -IB "$here/mapping.py" "$out/capture" "$1" "$2" "$out/physical.json" "$out/cec"
python3 -IB "$here/word.py" "$out/capture" "$out/cec" "$out/word"
python3 -IB "$here/domains.py" "$out/capture" "$out/cec" "$out/domains"
