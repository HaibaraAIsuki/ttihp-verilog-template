#!/usr/bin/env bash
set -euo pipefail
if [[ $# != 1 ]]; then
    echo "Usage: bash fpga/build.sh OUTPUT_DIRECTORY" >&2
    exit 2
fi
out=$(realpath -m "$1")
mkdir -p "$out"
cd "$(dirname "$0")/.."
oss=${OSS_CAD_SUITE:-"$HOME/opt/oss-cad-suite"}
xc7=${OPENXC7_ROOT:-"$HOME/opt/ppe-openxc7"}
db="$xc7/share/nextpnr/external/prjxray-db/zynq7"
part=xc7z010clg400-1
engine=${PPE_ENGINE:-src/ppe_engine.v}
top=${PPE_TOP:-src/project.v}
sources=("$engine" "$top" fpga/serial_master.v fpga/peer.v fpga/peripheral.v fpga/harness.v fpga/board.v)
xdc=experiments/receiver/board.xdc
# Build from an immutable input snapshot even while another candidate is edited.
for file in "${sources[@]}" "$xdc"; do
    mkdir -p "$out/input/$(dirname "$file")"
    cp "$file" "$out/input/$file"
done
cd "$out/input"
sha256sum "${sources[@]}" "$xdc" > "$out/sources.sha256"
"$oss/bin/yosys" -p "read_verilog ${sources[*]}; synth_xilinx -family xc7 -top board -flatten -nosrl; check -assert; write_json \"$out/board.json\""
"$xc7/bin/nextpnr-xilinx" --device "$part" --json "$out/board.json" --freq 50 \
    -o xdc="$xdc" -o fasm="$out/board.fasm"
"$xc7/bin/fasm2frames" --part "$part" --db-root "$db" "$out/board.fasm" "$out/board.frames"
"$xc7/bin/xc7frames2bit" --part_file "$db/$part/part.yaml" --part_name "$part" \
    --frm_file "$out/board.frames" --output_file "$out/board.bit"
sha256sum "$out/board.bit" > "$out/bitstream.sha256"
