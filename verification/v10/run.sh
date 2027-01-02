#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Run from any directory. The output must be a new, disposable folder.
set -euo pipefail
unset ABC
here=$(cd "$(dirname "$0")" && pwd)
root=$(realpath "$here/../..")
out=$(realpath -m "${1:?supply a new output directory}")
if [[ -d "$HOME/opt/oss-cad-suite/bin" ]]; then
    export PATH="$HOME/opt/oss-cad-suite/bin:$PATH"
fi
mkdir -p "$(dirname "$out")"
mkdir "$out"
cd "$root"
{ yosys -V; sby --version; boolector --version; yosys-abc -c version
  iverilog -V 2>&1 | sed -n '1p'; python3 -V
  riscv64-unknown-elf-gcc --version | sed -n '1p'
} > "$out/versions.txt"
{ sha256sum src/*.v sdk/{rv.ld,crt.S} v9/formal/*.{sv,sby}
  find verification/v10 -type f ! -name '*.pyc' -print0 | LC_ALL=C sort -z | xargs -0 sha256sum
} > "$out/inputs.sha256"

proof() {
    case "$1" in
        chip) bash "$here/top/run.sh" "$root" "$out/top" chip ;;
        progress) bash "$here/progress/run.sh" "$root" "$out/progress" "$here/top" ;;
        joint) bash "$here/edges/group.sh" "$root" "$out/joint" ;;
        mutations) python3 -IB "$here/edges/mutations.py" "$root" "$out/mutations" ;;
        slots) (
            cd "$root/v9/formal"
            mkdir "$out/slots"
            sby -f --prefix "$out/slots/mail" mailboxes.sby
            sby -f --prefix "$out/slots/launch" launch.sby
        ) ;;
        *) bash "$here/$1/run.sh" "$root" "$out/$1" ;;
    esac
}
worker() {
    local name
    for name in "$@"; do
        printf 'START %s %s\n' "$name" "$(date -u +%FT%TZ)"
        proof "$name" > "$out/$name.log" 2>&1
        printf 'PASS  %s %s\n' "$name" "$(date -u +%FT%TZ)"
    done
}
# Set V10_SERIAL=1 on memory-limited machines. Do not hide background failures.
if [[ "${V10_SERIAL:-0}" == 1 ]]; then
    worker chip cpu mem joint edges progress rx history slots link mutations
else
    worker chip joint history slots & a=$!
    worker cpu mem progress rx & b=$!
    worker link edges mutations & c=$!
    rc=0
    for pid in "$a" "$b" "$c"; do wait "$pid" || rc=1; done
    if ((rc)); then
        echo "Verification failed. Inspect $out/*.log" >&2
        exit 1
    fi
fi
sha256sum --quiet -c "$out/inputs.sha256"
python3 -IB "$here/report.py" "$out"
