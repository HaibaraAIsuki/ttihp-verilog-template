# Optional four-sample input filter

Each enabled GPIO lane changes its observed logic level after four consecutive equal samples from the existing two-flop synchronizer. An isolated disagreement leaves the last qualified value unchanged. A bypassed lane sees the original synchronized signal. The first synchronizer flop has one functional consumer. Its value never enters a protocol decoder or combinational filter.

The separate [RTL unit](ppe_sample_filter.v) stores three previous synchronized values plus a held output for each of four lanes. Its histories track the pins even while filtering is disabled. Reset clears history and held values. The [experimental integration](build_core.py) also disables all lane filters on reset or CLEAR. It uses the high four bits of the existing CONFIG byte as individual enables. The low four remain the open-drain mask. This overlay leaves the archived v3 core unchanged. The v4c resident candidate subsequently adopted the same qualification unit and mask encoding.

At 50 MHz qualification adds three observed engine clocks to a persistent transition. A 512-observation I²C WAIT consequently tolerates up to 506 additional clocks of SCL held low after master release in this fixture. The bypass path tolerates 509. This algorithm trades detection latency for digital pulse rejection. Enable only the lanes that need it.

## Reproduce

Run these commands from the repository root with Python, Icarus, Verilator, a C++ compiler and the existing OSS CAD Suite available.

```sh
out=runs/verification/filter
mkdir -p "$out"
iverilog -g2012 -s phase_tb -o "$out/phase.vvp" experiments/filter/ppe_sample_filter.v experiments/filter/phase_tb.sv
vvp "$out/phase.vvp"
python3 -B -m experiments.filter.build_core experiments/v3/ppe_engine.v "$out/engine.v"
bash verification/build_engine.sh "$out" "$out/engine.v"
python3 -B -m experiments.filter.campaign --library "$out/engine.so"
( source ~/opt/oss-cad-suite/environment && cd experiments/filter &&
  sby -f -d ../../runs/verification/filter/formal-prove filter.sby prove &&
  sby -f -d ../../runs/verification/filter/formal-cover filter.sby cover )
python3 -B -m experiments.filter.area --liberty runs/area/sg13cmos5l_stdcell_typ_1p20V_25C.lib
```

## Executed results

* Icarus checked 4,000 pulses at both polarities, 1–100 ns wide in 1 ns increments across 20 distinct phases of a 20 ns sampling period. Start phases avoid exact coincidence with the active clock edge. All tested pulses through 60 ns were suppressed. Of the 40 observations at each width, 2 at 61 ns, 20 at 70 ns and 38 at 79 ns passed. Every tested pulse of 80 ns or more passed. Another 256 mask/input sequences matched a run-length reference.
* In 312 I²C target write frames with a short SDA disturbance, the 156 cases with SDA filtering returned the intended byte. The bypass controls produced 24 corrupted bytes. In 408 noisy UART RX frames, all 204 cases with the RX lane filtered were correct. The remaining controls had 24 corrupted bytes. Other tests covered 56 stretch boundaries, 16 false-bus-free probes and both reset and CLEAR while running. A corruption expected in a negative control is explicitly scored as such.
* The arbitrary-lane run-length reference equivalence passed unbounded ABC/PDR. SymbiYosys reached three covers for high and low qualification and for a short disagreement returning to the held level. The assumptions require one reset edge before checking, then leave mask, incoming synchronized data and reset unrestricted. This proof covers the filter unit only.
* Yosys 0.71+140 mapped the four-lane standalone unit to 56 cells with 1,182.99 µm² total Liberty cell area. The complete isolated v3 engine changed from 97,741.69 to 99,051.84 µm², a 1,310.15 µm² increase (1.34%). Logic optimization differed between the two complete netlists. Both used the same 1.20 V, 25 °C CMOS5L library with SHA-256 `34163f3e7de9f854afac57332ba06f1739b78e7ac35660a8a5ddd39c570124ad`. These figures exclude pads, routing, clock tree and any SRAM macro.

The demonstration addresses the short-pulse behavior discussed in Table 10 of [NXP UM10204](https://www.nxp.com/docs/en/user-guide/UM10204.pdf) at one clock rate. These digital tests do not certify Fast-mode electrical compliance. The asynchronous input, pad threshold uncertainty, board rise/fall times, metastability and process/voltage/temperature variation require separate work. Pulse windows in nanoseconds scale with the actual engine clock.
