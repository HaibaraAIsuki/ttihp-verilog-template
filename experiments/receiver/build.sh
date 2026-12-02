#!/usr/bin/env bash
set -euo pipefail
out=$(realpath -m "${1:?provide output directory}")
mkdir -p "$out"
cd "$(dirname "$0")"
xc7=${OPENXC7_ROOT:-"$HOME/opt/ppe-openxc7"}
db="$xc7/share/nextpnr/external/prjxray-db/zynq7"
part=xc7z010clg400-1
"$HOME/opt/oss-cad-suite/bin/yosys" -p "read_verilog receiver.v fixture.v board.v; synth_xilinx -family xc7 -top board -flatten -nobram -nolutram -nosrl; check -assert; write_json \"$out/board.json\""
"$xc7/bin/nextpnr-xilinx" --device "$part" --json "$out/board.json" --freq 50 \
    -o xdc=board.xdc -o fasm="$out/board.fasm"
"$xc7/bin/fasm2frames" --part "$part" --db-root "$db" "$out/board.fasm" "$out/board.frames"
"$xc7/bin/xc7frames2bit" --part_file "$db/$part/part.yaml" --part_name "$part" \
    --frm_file "$out/board.frames" --output_file "$out/board.bit"
