#!/usr/bin/env bash
set -euo pipefail
if [[ $# != 1 ]]; then
    echo "Usage: bash fpga/build.sh OUTPUT_DIRECTORY" >&2
    exit 2
fi
out=$(realpath -m "$1")
mkdir -p "$out"
if [[ -e "$out/sources.sha256" || -e "$out/board.bit" ]]; then
    echo "This directory already contains a board build. Choose a new output directory." >&2
    exit 2
fi
cd "$(dirname "$0")/.."
oss=${OSS_CAD_SUITE:-"$HOME/opt/oss-cad-suite"}
xc7=${OPENXC7_ROOT:-"$HOME/opt/ppe-openxc7"}
db="$xc7/share/nextpnr/external/prjxray-db/zynq7"
part=xc7z010clg400-1
engine=${PPE_ENGINE:-src/ppe_engine.v}
defines=""
if [[ ${PPE_PORTABLE_RAM:-1} == 1 ]]; then defines="-D PPE_PORTABLE_RAM"; fi
if [[ ${PPE_PASSIVE_I2C:-0} == 1 ]]; then defines="$defines -D PPE_PASSIVE_I2C"; fi
printf '%s\n' "$defines" > "$out/defines.txt"
top=${PPE_TOP:-src/project.v}
extras=()
if [[ -n ${PPE_EXTRA_RTL:-} ]]; then
    read -r -a extras <<< "$PPE_EXTRA_RTL"
elif [[ "$engine" == src/ppe_engine.v && -f src/ppe_sample_filter.v ]]; then
    extras=(src/ppe_sample_filter.v)
fi
sources=("$engine" "$top" "${extras[@]}" fpga/serial_master.v fpga/peer.v fpga/onewire_target.v fpga/peripheral.v fpga/harness.v fpga/board.v)
extra_devices=${PPE_LAB_DEVICES:-0}
if [[ $extra_devices == 1 ]]; then sources+=(fpga/lab_devices.v); fi
if [[ ${PPE_TRAFFIC_HOST:-0} == 1 ]]; then sources+=(fpga/traffic_host.v); fi
xdc=experiments/receiver/board.xdc
if [[ ${PPE_PASSIVE_I2C:-0} == 1 ]]; then xdc=fpga/passive_i2c.xdc; fi
# Build from an immutable input snapshot even while another candidate is edited.
for file in "${sources[@]}" "$xdc"; do
    mkdir -p "$out/input/$(dirname "$file")"
    cp "$file" "$out/input/$file"
done
if [[ ${PPE_GUARD_PULSE:-0} == 1 ]]; then
    [[ ${PPE_PASSIVE_I2C:-0} == 0 ]] || { echo "Guard probe uses an idle survey page" >&2; exit 2; }
    python3 -B fpga/guard_probe.py "$out/input" "$out/guard-probe-manifest.json"
fi
if [[ ${PPE_TRAFFIC_HOST:-0} == 1 ]]; then
    [[ ${PPE_MEMORY_COUNTERS:-0} == 0 ]] || { echo "The two probes use the same debug pages" >&2; exit 2; }
    python3 -B fpga/traffic_probe.py "$out/input" "$out/traffic-manifest.json"
fi
if [[ ${PPE_MEMORY_COUNTERS:-0} == 1 ]]; then
    python3 -B fpga/memory_probe.py "$out/input" "$engine" "$top" "$out/probe-manifest.json"
fi
cd "$out/input"
sha256sum "${sources[@]}" "$xdc" > "$out/sources.sha256"
read_cmd="read_verilog $defines ${sources[*]}"
if [[ $extra_devices == 1 ]]; then
    # Keep the normal fixture source unchanged and layer the optional targets.
    other=(); for f in "${sources[@]}"; do [[ $f == fpga/peripheral.v ]] || other+=("$f"); done
    read_cmd="read_verilog $defines fpga/peripheral.v; rename peripheral lab_basic_target; read_verilog $defines ${other[*]}"
fi
if [[ ${PPE_BLOCK_RAM:-0} == 1 ]]; then
    read_cmd+='; select -assert-count 1 ppe_engine/m:memory; setattr -set ram_style "block" ppe_engine/m:memory'
fi
printf '%s\n' "$read_cmd" > "$out/yosys-read.txt"
"$oss/bin/yosys" -p "$read_cmd; synth_xilinx -family xc7 -top board -flatten -nosrl; check -assert; write_json \"$out/board.json\""
"$xc7/bin/nextpnr-xilinx" --device "$part" --json "$out/board.json" --freq 50 \
    -o xdc="$xdc" -o fasm="$out/board.fasm"
"$xc7/bin/fasm2frames" --part "$part" --db-root "$db" "$out/board.fasm" "$out/board.frames"
"$xc7/bin/xc7frames2bit" --part_file "$db/$part/part.yaml" --part_name "$part" \
    --frm_file "$out/board.frames" --output_file "$out/board.bit"
sha256sum "$out/board.bit" > "$out/bitstream.sha256"
