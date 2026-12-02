#!/usr/bin/env bash
set -euo pipefail
root=$(cd "$(dirname "$0")/../.." && pwd)
cd "$root"
out=$(realpath -m "${1:-runs/engine/v5-activity}")
ref="${2:-experiments/pad_release/ppe_engine.v}"
candidate="${3:-experiments/sram_idle/ppe_engine.v}"
mkdir -p "$out"
sed 's/^module ppe_engine (/module baseline_engine (/' "$ref" > "$out/baseline.v"
sed 's/^module ppe_engine (/module candidate_engine (/' "$candidate" > "$out/candidate.v"
sha256sum "$ref" "$candidate" src/ppe_sample_filter.v experiments/sram_idle/activity_top.sv verification/engine_bridge.cpp >"$out/inputs.sha256"
verilator --cc -DPPE_PORTABLE_RAM --top-module ppe_engine --Mdir "$out/obj" -CFLAGS '-fPIC' \
    experiments/sram_idle/activity_top.sv "$out/baseline.v" "$out/candidate.v" src/ppe_sample_filter.v
make -s -C "$out/obj" -f Vppe_engine.mk -j2 Vppe_engine__ALL.a
cp verification/engine_bridge.cpp "$out/bridge.cpp"
cat >>"$out/bridge.cpp" <<'CPP'
extern "C" std::uint64_t sim_metric(Simulator *s,unsigned key) {
    switch(key) {
        case 0:return s->dut.old_reads;
        case 1:return s->dut.new_reads;
        case 2:return s->dut.writes;
        case 3:return s->dut.old_edges;
        case 4:return s->dut.new_edges;
        case 5:return s->dut.old_read_edges;
        case 6:return s->dut.new_read_edges;
        default:return s->cycles;
    }
}
CPP
vr=$(verilator --getenv VERILATOR_ROOT)
c++ -DPPE_HAS_FIFO -O2 -fPIC -shared -pthread -std=c++17 -I"$out/obj" -I"$vr/include" \
    -I"$vr/include/vltstd" "$out/bridge.cpp" "$out/obj/Vppe_engine__ALL.a" \
    "$vr/include/verilated.cpp" "$vr/include/verilated_threads.cpp" -o "$out/engine.so"
echo "$out/engine.so"
