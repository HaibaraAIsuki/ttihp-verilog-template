#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
unset ABC
here=$(cd "$(dirname "$0")" && pwd)
root=$(realpath "$here/../..")
out=$(realpath -m "${1:?give a fresh directory}")
if [[ -d "$HOME/opt/oss-cad-suite/bin" ]]; then
    export PATH="$HOME/opt/oss-cad-suite/bin:$PATH"
fi
mkdir -p "$(dirname "$out")"
cd "$root"
python3 -IB "$here/gen.py" "$root" "$out"
{ yosys -V; sby --version; boolector --version; python3 -V
  iverilog -V 2>&1 | sed -n '1p'
} > "$out/versions.txt"
sha256sum src/{owned,picorv32,tt_um_haibara_ppe1_cplus}.v \
    verification/v10/cpu/{generate.py,cpu.sv} verification/v10/top/glue.vh \
    verification/retirement/*.{py,sh,vh,sby,sv} > "$out/inputs.sha256"
(
    cd "$out"
    iverilog -g2012 -s test -o jump.vvp "$root/src/picorv32.v" "$here/jump_tb.sv"
    for cmd in 002000ef 006000e7 007000e7 fffff0ef fb1080e7; do
        vvp -N jump.vvp "+cmd=$cmd" +expect=55 +writes=1
    done
    for cmd in 008000ef 00d000e7; do
        vvp -N jump.vvp "+cmd=$cmd" +expect=8 +writes=2
    done
    # A FENCE must pass PC 4 and stop on the EBREAK at PC 8, independent
    # of fm, predecessor/successor masks, rd, rs1 or aliases.
    for cmd in 0000000f 0000008f fff0808f ffff8f8f 0ff0000f 8330000f 0100000f; do
        vvp -N jump.vvp "+cmd=$cmd" +expect=55 +writes=1 +pc=8
    done
    for cmd in 00000000 ffffffff 00000001 0000001f 0000100f 0000208f \
               00000073 00100073 000000f3 00108073 c00020f3 02001093 \
               42005093 020000b3 400010b3 00003083 00003023 00002063 \
               000010e7 000000af 0000008b 000000d3; do
        vvp -N jump.vvp "+cmd=$cmd" +expect=55 +writes=1 +pc=4
    done
) > "$out/jumps.log"
(
    cd "$out"
    sby -f -j "${JOBS:-3}" dispatch.sby > dispatch.log 2>&1
    sby -f -j "${JOBS:-3}" effect.sby > effect.log 2>&1
)
sha256sum --quiet -c "$out/inputs.sha256"
python3 -IB "$here/report.py" "$out"
