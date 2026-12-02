# PPE-1 core verification

This directory checks the engine and its interfaces independently of the four protocol peers. Each experimental revision uses the same host and pin observations as its hardware. The ASIC-flow report, FPGA tests and protocol conformance boundaries belong in the [project progress record](../docs/PROGRESS.md) and [protocol verification records](../verification/README.md).

## Reproducing the checks

Run from the repository root with Python 3, Icarus, Yosys, SymbiYosys and Boolector available on PATH. Use the same installation for both `iverilog` and `vvp`. The test generator needs only the Python standard library. All generated files are written under the ignored `runs/engine/` directory.

```sh
for revision in 1 2 3; do
  python3 -B formal/check_engine.py --revision "$revision" --tests prove rtl gates
done
python3 -B formal/netlist_equivalence.py --logic 1 2 3 --macro
python3 -B formal/mutation_test.py
python3 -B formal/check_sram.py --exhaustive-crc
(cd formal && sby -f --prefix ../runs/engine/sram-a sram_engine.sby)
(cd formal && sby -f --prefix ../runs/engine/sram-b sram_b_engine.sby)
(cd formal && sby -f --prefix ../runs/engine/sram-c sram_c_engine.sby)
(cd formal && sby -f --prefix ../runs/engine/release engine.sby)
experiments/v3/check_uart.sh
experiments/v3/check_spi.sh
```

The local campaign used Yosys 0.71+140 (`0aea618d4`), SBY v0.71-7-gb21f778, Boolector 3.2.4, Icarus 14.0-devel (`a2f4a3ac1`), Verilator 5.055-devel and Python 3.11.6. The equivalent-cell scripts validate file hashes before using the [CMOS5L standard-cell Liberty and models](https://github.com/IHP-GmbH/IHP-Open-PDK/tree/e73adb4045731ddec21634146d536380057f6a26/ihp-sg13cmos5l/libs.ref/sg13cmos5l_stdcell) or the [macro example functional Verilog](https://github.com/TinyTapeout/ttihp-cmos5l-sram-example/tree/15ac9bc8560384d1ca7b24e5df0b7b82357d98db/test/sram_model). To reuse the latter locally, pass `--models /path/to/test/sram_model` to the SRAM and equivalence scripts.

## What ran on December 3, 2026 (Shanghai time)

| Archived source | Source SHA-256 prefix | SBY safety result | Reachability | Checked rising edges per implementation |
|---|---|---|---|---:|
| v1, 64 words | `3b896eda4648a7a9` | Induction, depth 6 | 5/5 | 687,722 RTL and 687,722 mapped |
| v2, sampled branch and explicit failure | `b0e6eae2192f7555` | Induction, depth 6 | 8/8 | 695,223 RTL and 695,223 mapped |
| v3, two independent byte queues | `090e7592b6a0db99` | Induction, depth 6 | 14/14 | 1,043,159 RTL and 1,043,159 mapped |
| v4a, 256-word synchronous store and address windows | `0fda46782e88012d` | Induction, depth 7 | 18/18, plus final word | 728,873 portable RAM and 728,873 vendor RAM |
| v4b, cooperative stop and hot recovery | `538f8a49fe8616a2` | Induction, depth 7 | 23/23, plus final word | 723,003 portable RAM and 723,003 vendor RAM |
| v4c, image CRC and four-sample filtering | `07b8f95ed76ac527` | Induction, depth 12 | 34/34, plus final word | 1,827,934 portable RAM and 1,827,934 vendor RAM |

A row counts the same input edges once per implementation. These are command/ISA traces. A single protocol byte can require many edges. The four seeds were 1203, 57005, 31337 and 65535. Each register-store seed used 1,500 random trials plus directed extrema. Each macro seed used 500 resident-program trials, additional mixed programs, queue traffic and directed extrema. In v4c the first seed flipped each of 4,096 bits of a full image separately and reused the original expected checksum. All 4,096 uploads were rejected before execution, including after recovery with PARK.

The [reference interpreter](engine_model.py) keeps the program as a list of accepted words, the FIFOs as byte lists and instruction time as a remaining budget. The hardware uses an indexed memory, two-slot rings and an elapsed counter. The [edge comparator](engine_trace_tb.sv) checks status flags, result, drive data and enables after every rising edge. It also checks both queue pages on revisions that expose them. The SRAM tests compare each implementation with the same reference. The model accepts arbitrary preloaded memory behind the hardware's written frontier.

## Unbounded safety statements

The sole initial environment requirement for the engine proof is an active reset on the first sampled edge. Later command values, pin histories, data and resets are unrestricted. Unreset SRAM and queue storage can power up arbitrarily. The assertions check all clocked executions under this model.

- An accepted START uses exactly the uploaded length. An arbitrary watched address may retire only after a valid write since the last invalidation. The fetched word equals that write. In the synchronous-SRAM revisions a separately tracked registered read address must equal the actual PC, including the first instruction, branch destination, repeated wait and queue stall.
- Every valid opcode has a specified next PC, state transition and side effects. Invalid fetches, reservations, loop counts, recursion and I/O expectations raise fault where required. The assertions check masked data/direction updates, open-drain behavior, wait and delay counters, receive/transmit shifts, bounded calls, safe stop and reset.
- A separate shift-register reference proves FIFO admission, ordering, counts, empty readout, simultaneous legal host/engine transfers and blocking behavior. A push to an empty FIFO cannot bypass into a same-edge read. A full FIFO has no same-edge replacement. Each finite budget has its defined last observation. An indefinitely blocked program can still accept a hard stop.
- v4b/v4c add PARK preserving the validated image, selection clearing context, RXPOP draining a prior valid byte after fault, and REQUEST observed at CHECKPOINT on the same edge. An arbitrary program can loop forever. A universally bounded graceful stop is not promised.
- v4c checks the CRC recurrence against an independently generated binary matrix, reverses the recurrence for one input word and checks a single changed payload bit changes its CRC. Once CRCs differ, two equal subsequent input words preserve the distinction because each word transform is invertible. Matching SEAL is optional, locks further appends and survives PARK. Mismatch invalidates the full frontier. CRC detects errors and provides no authentication.
- v4c checks every enabled lane against a counter of consecutive samples conflicting with its held level. Four consecutive synchronized samples change the result. Bypass lanes preserve the two-flop observation point. Filter-state probes only observe internal state and supply induction invariants. Data, commands and pins remain unconstrained.
- The separate capacity witness really takes 256 append edges, selects window [255,255] and completes an END stored at address 255. It reaches its cover at solver step 261. This task has directed assumptions; the safety task has no such sequence constraint.

The physical macro contract was checked separately by sequential equivalence of the portable memory and the unchanged vendor functional model under the chip's exact port ties. In particular, all 16 write-mask bits are high, the BIST port is disabled and a write never requests a simultaneous read. All 4,112 compare points (256 × 16 stored bits and 16 output bits) proved. Uninitialized state is coupled between the two memory descriptions for this equivalence; the engine's independent frontier proof prevents the use of unwritten words. This is a digital macro-port contract. Analog memory timing, retention and power delivery require physical checks.

## Functional mapping and sensitivity

Using the same typical 1.20 V / 25 °C library, the standalone v1/v2/v3 cores mapped to 3,805 / 3,812 / 4,150 cells and 94,155.4152 / 94,280.2308 / 97,741.6902 µm². Small mapping differences can arise from tool version, ordering and naming. These measurements exclude the serial host, routed wiring, fillers, power network and SRAM macro. The three generic-to-IHP functional equivalence runs proved 1,136 / 1,136 / 1,192 compare points. Four-state gate simulations above have no SDF delay annotation.

The v3 mutation test creates 12 temporary single-fault designs. All 12 generated an edge mismatch, including a one-clock shift, unsafe open-drain drive, swapped shift order, synchronizer bypass, PC wrap, wrong target sense, loss on simultaneous FIFO traffic and queue reversal. This quantifies the sensitivity of these tests to these specific changes.

## Failures that shaped the implementation

1. Intermediate v2 four-state mapped simulation left PC bit 0 unknown after reset, then produced unknown outputs on the first valid fetch. All three uploaded words were known. A SAT query on the exact mapped CMOS5L network proved PC and output controls become zero on the reset edge for every binary initial state. The gate decomposition had reconvergent X pessimism. Splitting the increment into bit zero and a carry into the upper six bits removed the failure on the tested mapping. Repeat four-state checks on each newly mapped design.
2. A reachable v4c counterexample ended an image inside a subroutine and submitted a bad SEAL. Image invalidation cleared length, but the saved return address still had a valid flag. The proof failed at step 8. Clearing that flag when invalidating the image fixed the invariant. A late, well-formed REQUEST is now harmless when a program has just reached DONE. The regression exercises both sequences.
3. A resolved SPI pull-up peer detected a second falling CS edge at END when the v3 program had been driving an inactive high. The output data and enable can change in different simulator delta cycles. The [stream firmware](../experiments/v3/stream_spi.py) now explicitly releases CS and SCLK with their idle data held, and executes END on the following engine edge. All eight mode/rate tests then observed exactly one selection per burst. This observation motivates pad timing analysis. A delta transition does not establish a measured electrical pulse width.

## Streaming demonstrations on public Tiny Tapeout pins

- UART TX and RX each processed 252 back-to-back 8N1 frames without a new START per byte. The serial host loaded the firmware and moved each FIFO byte while the UART peer ran. Trials used 32 and 434 clocks per bit at 50 MHz, with independent peer bit periods at approximately −2%, nominal and +2%. Additional frames exercised false starts, full receive queues, bad stops, and abort release.
- SPI moved 32 bytes in both directions under one active chip select in each of four modes and two clock settings. Within each byte the checked half-period was 10 or 50 clocks at 50 MHz. All eight bursts passed (256 byte pairs). The host intentionally stopped servicing the interface after preloading two bytes. The engine paused at an idle-clock byte boundary, kept the peripheral selected and resumed in order. The demonstrated peer permits interbyte idle extension. This test does not promise continuous 2.5 MHz full-duplex payload throughput across a slower host link.
- These two simulations use external pin-level peers in HDL. FPGA and external-device results must be reported separately. Two-flop synchronization and sample qualification do not prove a pad's voltage levels, metastability rate, rise/fall time or bus compliance.

## Routed chip equivalence and the GPIO release revision

On December 3, 2026 (Shanghai), the archived V4d release-edge RTL `c8384834d3d53240` passed all architectural induction properties at depth 12, all 46 regular reachability goals and the separate last-word witness at step 261. It passed 1,827,934 rising-edge comparisons each with the portable RAM and pinned IHP macro. Its additional assertions require the old driven data to survive a normal release and preclude high data on a newly enabled open-drain line. The [release experiment](../experiments/pad_release/README.md) records the physical bounds and their exclusions.

The full [routed equivalence checker](routed_equivalence.py) compared the V4c original route, V4d aligned route and V4d explicitly sized WEN route with their own RTL snapshots. All three passed. All 233 clocks reduced to the same positive edge, all 233 state bits had an unambiguous bijection, and every state bit's next value and every public pin agreed for **every binary input and state**. The checker cuts only the common SRAM read word and observes all 16 other physical macro ports, including the macro clock, address, enables, write data, mask and BIST ties. Its paired macro read input is unconstrained. The vendor macro equivalence and uploaded-word validity checks above justify its use for a shared image.

A separate two-edge reset base case starts the models from independently arbitrary state and independent unknown macro words. All reset-edge external inputs apart from asserted reset may vary independently between edges. After this base case a second SAT result proves the observation relation persists for every following edge. Bytes in unoccupied FIFO slots can differ independently forever. Any occupied bytes must agree in order. Separate witnesses demonstrate that the relation admits empty queues with different stale payloads and also full queues. Functional single-reset-edge safety is checked in the earlier engine proof. Three deliberately inverted routed outputs per build gave counterexamples at GPIO enable, an SRAM address bit and a next-state bit. Two-state equivalence does not establish physical timing, metastability behavior or four-state simulator semantics.

An initial generic sequential-equivalence attempt left 235 compare points inconclusive. The final method performs a complete register bijection followed by an explicit combinational SAT check of the entire transition function. It rejects any unmatched state, non-clocked residual black box, unexpected macro port or ambiguous alias. Ignoring unconverged points would not have justified equivalence.
