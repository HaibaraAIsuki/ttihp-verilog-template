#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
src=$(realpath "$1")
out=$(realpath -m "$2")
mkdir -p "$out"/{mail,bmc,align}
if [[ $# == 2 ]]; then
    cd "$out/bmc"
    python3 -IB "$here/fixture.py" "$src"
    cp "$src/src/router.v" "$here"/{pair.sby,release.sv,table/boundary.sv} .
    sby -f pair.sby >pair.log 2>&1 || { tail -26 pair.log; exit 1; }
    grep 'DONE (' pair.log
    python3 -IB "$here/legacy.py" "$src" "$out/compat"
    python3 -IB "$here/equivalence.py" "$src" "$out/opt"
    cd "$out/align"
    python3 -IB "$here/align/short.py" "$src"
    cp "$here"/align/short.{sby,vh} .
    sby -f short.sby >short.log 2>&1 || { tail -26 short.log; exit 1; }
    grep 'DONE (' short.log
    test "$(grep -c 'Reached cover statement in step' short.log)" = 8
    bash "$here/align/sim.sh" "$src" "$out/align"
fi
bash "$here/table/replay.sh" "$src" "$out/table" "${@:3}"
bash "$here/pad/replay.sh" "$src" "$out/pad" "${@:3}"
cd "$out/mail"
python3 -IB "$here/mail/build.py" "$src"
bash "$here/mail/replay.sh" "$src" "${@:3}"
