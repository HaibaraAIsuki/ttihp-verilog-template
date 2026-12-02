# Engineering progress

**Candidate update, 2026-12-03.** An integrated experimental PPE-1 is now the Tiny Tapeout top. The [operating instructions](../info.md) describe the current downloadable hardware. The earlier planning and receiver experiments below are retained as dated records. Release criteria and owner sign-off remain open.

## Initialization · 2026-12-02

Input snapshot and local Git state are recorded in [HANDOFF.md](../../HANDOFF.md). Status is requirements and architecture planning.

| Environment inspected | Finding |
| --- | --- |
| Linux x86_64, default shell PATH | Git 2.43.0, VS Code 1.138.0, gh 2.45.0, Make 4.3, Python 3.12.3, Icarus/vvp 12.0, Verilator 5.020, GTKWave 3.3.116, Docker CLI 29.8.1. |
| Default Python | PyYAML 6.0.1 available. cocotb and LibreLane absent from this interpreter. |
| Existing OSS CAD Suite | In a subshell, source ~/opt/oss-cad-suite/environment. Version probes succeeded for Yosys 0.71+140, SBY v0.71-7-gb21f778, Boolector 3.2.4, Z3 4.15.5, Icarus 14.0 development and cocotb 2.1.0.dev0+41564633. The template CI pins cocotb 2.0.1. |
| Physical design tools | LibreLane, OpenROAD and KLayout were not found on the inspected paths. PDK and PDK_ROOT were unset; no local CMOS5L PDK was identified in the checked locations. Docker daemon and container contents were outside this check. |

## Checks executed on the imported template

| Check | Command or comparison | Observed outcome |
| --- | --- | --- |
| Template provenance | Compare imported tracked files against pinned upstream main | All four workflow files match byte for byte. Only the tile declaration differs across the upstream files. |
| Metadata | Parse info.yaml, check tile value, source paths and all 24 pin keys | Declares 8x4 and resolves the template source. Metadata for the actual design remains pending. |
| RTL elaboration | `iverilog -g2012 -tnull -s tb src/project.v test/tb.v` | Exit 0 using system Icarus 12.0. |
| Lint | `verilator --lint-only --top-module tt_um_example src/project.v` | Exit 0 using system Verilator 5.020. |
| Upstream RTL smoke test | In a temporary copy of src/ and test/, activate the suite and run the commands below from test/ | test.test_project passed, 1 run, 0 failures, 0 skips. It checked the sample adder with 20 + 30 = 50. The results checker exited 0. |

```bash
(
  source ~/opt/oss-cad-suite/environment
  cd test || exit 1
  make -B && "$(cocotb-config --python-bin)" -m cocotb_tools.check_results results.xml
)
```

The smoke test used the suite's bundled Icarus and cocotb. No software installation or system configuration change was needed.

## GitHub Actions template smoke test · 2026-12-02

[Run 46899169246](https://github.com/HaibaraAIsuki/ttihp-verilog-template/actions/runs/46899169246) tested [commit 2e0f7c5870c107a76abd4ba2bca550267c737f36](https://github.com/HaibaraAIsuki/ttihp-verilog-template/commit/2e0f7c5870c107a76abd4ba2bca550267c737f36) on `main`. AI assistance covered the dispatch, artifact inspection and this record. Owner review of the result is pending.

The baseline commit used `[skip ci]` to suppress automatic push workflows. The following commands dispatched only `test.yaml` and retrieved its evidence. A new dispatch on main will test the current branch tip. Use the linked run to inspect the tested revision.

```bash
gh api repos/HaibaraAIsuki/ttihp-verilog-template/actions/workflows/test.yaml/dispatches -f ref=main
gh run watch 46899169246 -R HaibaraAIsuki/ttihp-verilog-template --exit-status --interval 8
gh run download 46899169246 -R HaibaraAIsuki/ttihp-verilog-template -n test-results -D test/sim_build/github-46899169246
```

The job succeeded with Icarus 12.0 and cocotb 2.0.1. The log and downloaded XML agree on one pass, zero failures and zero skips. The sole assertion in `test.test_project` checks the sample adder output for 20 + 30. The simulation lasted 100,000 ns and reported seed 1796220533. The runner warned that the summary action targeted Node.js 20 and ran on Node.js 24. The summary and artifact upload both succeeded.

The remote 8x4 declaration was checked separately. The RTL, tests and workflows match the pinned upstream template. The test covers only the sample logic. GitHub lists 2027-03-02 as the expiry date for the [test-results artifact](https://github.com/HaibaraAIsuki/ttihp-verilog-template/actions/runs/46899169246/artifacts/15615156756). The downloaded files are in the ignored simulation build directory and may be removed by a clean.

| File | SHA-256 of downloaded file |
| --- | --- |
| results.xml | `826f3437d331685471df235b79058640e1d77057e855f838d3fe4ced9b71009b` |
| tb.fst | `6941623b0c8debd6da5f0edb719dfb32b67f35d6fd378aaea1e057b81d84cc07` |

## ACZ702 V2.2 board identification · 2026-12-03

AI-assisted hardware check on the Zynq-7010 board. `lsusb -d 0403:6014` identified the Digilent USB interface. The per-device udev rule retained user read/write access after USB re-enumeration. The kernel log also showed repeated disconnects of the upstream hub during the session. The cause and long-term connection stability remain open.

Earlier openFPGALoader and OpenOCD scans timed out. A direct Python 3 scan with libftdi 1.5 received `fa 39` for the MPSSE command `39`. Three reads using command `3d` returned the same two IDCODEs. The successful scan used MPSSE mode 2, direction mask `0b` and a 2 ms latency timer. Command bytes in hex, with a separate USB write and read per row, were:

```text
8a 86 1d 00 80 08 0b 85 87
4b 04 1f 87
4b 03 02 87
3d 07 00 00 00 00 00 00 00 00 00 87
4b 02 03 87
```

The fourth row returned `93 20 72 13 77 04 a0 4b`. Reading little-endian words gives `0x13722093` for the XC7Z010 PL and `0x4ba00477` for the Arm debug access port. The installed OpenOCD `target/zynq_7000.cfg` ignores the top version nibble of the PL ID. This establishes JTAG access only. FPGA configuration, flash programming and PPE-1 testing were outside this check.

## Synchronous sampling experiment · 2026-12-03

AI drafted and ran the standalone [circuit](../../experiments/sampling/sample_compare.v) and [testbench](../../experiments/sampling/tb.sv) for architecture review. SHA-256 prefixes are `defb4de956f7` and `12dd9fd3dca1` respectively. The two-cycle delay is illustrative. Owner review is pending.

```bash
cd experiments/sampling
iverilog -g2012 -s tb -o /tmp/ppe-sampling.vvp sample_compare.v tb.sv && vvp /tmp/ppe-sampling.vvp
verilator --lint-only -Wall sample_compare.v
(
  source ~/opt/oss-cad-suite/environment
  yosys -Q -T -p 'read_verilog sample_compare.v; synth_xilinx -family xc7 -top sample_compare -noiopad -noclkbuf; check -assert; stat'
)
```

Icarus passed 15 edge checks covering short and held pulses, consecutive events and synchronous reset during a pending event. Verilator lint passed. Yosys 0.71+140 mapped the isolated circuit to seven FDRE cells and one INV, with zero structural check problems. Clock buffers and I/O pads were excluded. The board wrapper, physical timing and on-board test are pending. This experiment sits outside the TT source list.

## Programmable receiver on ACZ702 V2.2 · 2026-12-03

The owner requested a Verilog prototype and hardware verification. AI implemented the [experimental engine](../../experiments/receiver/receiver.v), board fixture, host tools, simulation and formal checks, and executed the runs below. The provisional instruction format, capacity and test link await owner review. The TT top and source list still target the adder.

### What ran

One PL configuration hosts a single synchronous receiver, a 32-slot waveform generator and a USER1 JTAG link. The only user pad is the 50 MHz clock input on U18. The host resets the engine, appends instructions in order and declares the image length at start. Reset invalidates storage through the length register. The host loads waveform bits separately and polls the status after execution. The test requires a stable command through the synchronized UPDATE pulse and settled result before capture. It uses 1 MHz JTAG with pauses. This fixture assumes a trusted host.

The experimental register store holds 16 words of 16 bits. Bits 15–13 select wait-low, wait-high, delay, shift, loop, expect or finish (codes 0–6). Wait accepts a matching level on any of the first argument + 1 observations. Delay occupies argument + 1 cycles. Shift inserts the current sample at bit 7. Loop branches to the word index in the argument until eight samples have accumulated. Expect compares the sample against bit 0. Finish requires eight samples. Faults persist until reset. One frame is received per start.

| Cases in board.log, inclusive | Stimulus | Result |
| --- | --- | --- |
| 0–256 and 257–513 | UART 8N1, 434 and 5,208 cycles per bit respectively. Each program occupies 18 bytes. | Each run recovered all 256 byte values and rejected a low stop bit. |
| 514–770 | Pulse widths of 8 or 24 cycles in a 32-cycle slot. Sample 16 cycles after high. Program occupies 12 bytes. | All 256 bytes recovered. A missing pulse caused a timeout. |
| 771–775 | Empty image, length mismatch, illegal opcode, out-of-image branch and fall-through | All produced the expected fault. |

Icarus 12.0 and the physical XC7Z010 each passed 776 comparisons. The final hardware run loaded the PL once and replaced programs over JTAG. The last command reset the receiver. Only volatile PL configuration was written. Verilator 5.020 lint passed after marking reserved command bits unused. Earlier JTAG initialization timed out and INIT_B was low on one attempt. Draining the adapter response and polling INIT_B resolved the retries.

SBY with Boolector proved the receiver assertions by induction (depth setting 6) assuming reset on the first clock. These cover length and sample bounds, status consistency, reset, invalid starts and blocking retirement beyond the image. Reachability checks found fault after running at step 5 and completion at step 20 within a 32-step bound. The proof excludes the JTAG fixture and protocol timing.

Yosys 0.71+140 and [openXC7 release 2026-11-27](https://github.com/openXC7/distribution/releases/tag/2026-11-27) built the PL image. The release archive checksum was verified before extraction into the user directory. The complete fixture used 429 LUTs and 392 flip-flops. The routed clock estimate passed 50 MHz. nextpnr warned that DRCK used its default 50 MHz constraint. Clock-domain crossing, external input phase, oscillator mismatch, continuous frames, invalid pulse widths, physical I/O and ASIC timing remain unverified.

### Reproduction

From the repository root, use a fresh output directory to preserve the captured logs. The last command replaces the board's volatile PL design. Omit the configuration argument to rerun on the existing receiver bitstream.

```bash
cd experiments/receiver
out=$(mktemp -d)
python3 -B demo.py --vectors "$out/test.vec"
verilator --lint-only -Wall --top-module fixture fixture.v receiver.v
iverilog -g2012 -s tb -o "$out/rtl" receiver.v fixture.v tb.sv
vvp "$out/rtl" +vectors="$out/test.vec"
(source ~/opt/oss-cad-suite/environment && sby --prefix "$out/check" check.sby)
bash build.sh "$out"
python3 -B demo.py --configure "$out/board.bit"
```

Local evidence is under `runs/receiver/` (ignored by Git). `SHA256SUMS` identifies the source snapshot, test vectors and configuration. The tested bitstream SHA-256 is `9a7c0ed2d098192eaddc1165c3a00d6b05442c5799c5828077bce5f4effb677a`. Rebuilding can change the bitstream header timestamp. Logs are `board.log`, `sim.log`, `formal.log` and `build.log`.

## ASIC area and GPIO experiments

2026-12-03. AI drafted the bidirectional GPIO candidate, its checks and the area sweep. Owner review is pending. Local input hashes are in `runs/area/inputs.sha256`. Receiver and GPIO RTL SHA-256 prefixes are `b70c5064cfc7` and `c8b38892fec1`.

### Cell area before placement

From the repository root, run `python3 experiments/measure_area.py`. The [script](../../experiments/measure_area.py) checks the hashes of the upstream Liberty and LEF files. Yosys 0.71+140 mapped each block independently with dfflibmap and ABC at typical 1.20 V, 25 °C, without a timing constraint. All six structural checks passed. The sum of LEF cell rectangles agrees with the Liberty total to within 1.1 µm² for each design. [Pinned IHP CMOS5L library](https://github.com/IHP-GmbH/IHP-Open-PDK/tree/e73adb4045731ddec21634146d536380057f6a26/ihp-sg13cmos5l/libs.ref/sg13cmos5l_stdcell)

| Block | Program bytes | Cells | Flip-flops | Liberty area (mm²) |
| --- | ---: | ---: | ---: | ---: |
| Original receiver | 32 | 922 | 298 | 0.024939 |
| Expanded receiver | 64 | 1,688 | 557 | 0.046267 |
| Expanded receiver | 128 | 3,021 | 1,072 | 0.087940 |
| Expanded receiver | 256 | 5,933 | 2,099 | 0.171658 |
| Expanded receiver | 512 | 11,362 | 4,150 | 0.337439 |
| GPIO bank | — | 134 | 42 | 0.002825 |

The expanded variants widen the PC, length, address and branch checks in temporary copies. Their results apply to area only. The receiver totals include register storage and combinational read selection. They exclude external host transport, TX, FIFO, GPIO, physical margins and routing. Full reports and the cross-check are in `runs/area/`. The TT top is still the template adder.

### GPIO and receiver checks

The GPIO bank passed Verilator 5.020 lint and Icarus 12.0 elaboration. SBY with Boolector proved its digital assertions by induction with an initial reset assumption and depth setting 8. Reset/inactive priority, drive-mode stability, mask preservation, open-drain behavior and input history are covered. Both covers were reached within five steps. The assertions describe behavior at clock edges.

The UART path passed 120 single-frame RTL checks using the original 434-cycle program, a 20 ns clock, ten odd start offsets from 1 to 19 ns, bit periods of 8,506 / 8,680 / 8,854 ns and data 00 / FF / 55 / AA. The testbench checks completion, fault, received byte and released output enables. These directed tests exclude analog metastability, physical delays and continuous traffic. The GPIO bank has yet to run on the FPGA.

From the repository root, reproduce the checks in a fresh directory.

```bash
cd experiments/gpio
out=$(mktemp -d)
verilator --lint-only -Wall gpio_bank.v
iverilog -tnull gpio_bank.v
PYTHONPATH=../receiver python3 -B -c 'from demo import uart; print(*(format(w,"04x") for w in uart(434)), sep="\n")' > "$out/uart.hex"
iverilog -g2012 -s uart_path_tb -o "$out/uart" gpio_bank.v ../receiver/receiver.v uart_path_tb.sv
vvp "$out/uart" +image="$out/uart.hex"
(source ~/opt/oss-cad-suite/environment && sby --prefix "$out/check" check.sby)
```

Captured simulation and formal results are under `runs/gpio/`. Integration of output instructions, host loading, payload queues and the production TT wrapper remains open.

## PPE-1 verification backlog

| Milestone | Evidence needed | Status |
| --- | --- | --- |
| ISA, PC and fetch | Compare retirement with an executable model. Prove PC/fetch bounds on fall-through, branch, invalid entry and partial load. | Planned |
| Reset, switching and GPIO | Start from unconstrained volatile state. Prove safe drive enables, masked updates, open-drain behavior, safe handover and exclusion of fetch during incomplete load. Cover a reachable load/run/switch path. | Planned |
| Timer | Prove cycle count, expiry pulse and reset/cancel priority for zero, one and maximum count once semantics are selected. | Planned |
| Protocol RTL tests | Peer models and constrained-random stimulus with seeds for jitter, stalls, NACK, reset mid-transfer and other role-specific errors. | Planned |
| Synthesis and physical closure | IHP mapped area and macro footprint, TT placement/routing and timing reports, gate-level simulation, GDS and precheck artifacts from the same revision. | Planned |

The entries above track the production design. FPGA evidence covers the experimental receiver. The GPIO bank has separate digital proofs and an RTL integration test. The production ISA, assembler, full protocol suite and physical ASIC results are pending.

## First phase deliverables

- [ ] Define role, rate, pins, electrical dependencies and acceptance trace for each candidate protocol.
- [ ] Count bytes and worst-case cycles for transmit, reactive sampling, timeout and handover paths. Compare single-image reload time with resident-image switching.
- [ ] Compare actual CMOS5L memory candidates with a small register-store baseline. List required physical/timing views and clock margins before sizing the core.
- [ ] Review the architectural and ISA options with the owner and record resolutions in DECISIONS.md.
- [ ] After review, exercise a minimal loader-to-pin path against a reference trace; add the first reset, bounds and GPIO properties. Record results with assumptions and revision.

## Integrated development run, 2026-12-03

The dated receiver baseline above is independent of these full-chip measurements. The owner authorized the ACZ702 board run and publishing to the separate codex/ppe1-asic-v1 branch. No submission form was sent. AI authored the RTL, assembly examples, tests and this report. Human architecture and hardware review remain pending.

- The [first RTL action](https://github.com/HaibaraAIsuki/ttihp-verilog-template/actions/runs/46944998262) and [datasheet action](https://github.com/HaibaraAIsuki/ttihp-verilog-template/actions/runs/46945014280) passed on commit 4893f06. Follow the [first GDS job](https://github.com/HaibaraAIsuki/ttihp-verilog-template/actions/runs/46945006214) for its separate state.
- V1 in the Zynq programmable logic passed 132 directed transactions with board-local peers. Waveform review then found an I²C clock error despite valid data. The smallest read bit periods were 498 and 123 ticks, below the required 500 and 125 at 50 MHz. Increasing the low interval by two ticks corrected this. A second 384-case hardware run checked the corrected timing, including 86 I²C cases. A digital tick check does not measure electrical rise time.
- V2 added a conditional input branch plus an explicit fault. Its I²C read image fits in 64 words, finishes STOP for ordinary NACK and releases the pins immediately on an unrecoverable stuck-clock timeout. The 236-case board run included all 16 initial TAP states and 36 reset, deselection or ABORT injections. See the [board fixture](../../fpga) and [v2 examples](../../experiments/v2/programs).
- V3 adds two-entry queues that the host can service while the engine runs. A public-pin RTL UART regression exercised 504 continuous frames, both directions, with no per-byte START. Six cocotb tests passed on the integrated V3 RTL, including independently decoded UART, SPI, I²C and JTAG. Run the commands in [test/README.md](../../test/README.md) and [the streaming check](../../experiments/v3/check_uart.sh).
- Formal checks on V3 include the engine and queue state, arbitrary initialized program storage, output safety, host framing and recovery from loss of selection. Run `sby engine.sby` and `sby host.sby` from the formal directory. The host proof replaces the engine outputs with unconstrained signals and assumes an initial inactive/reset edge. An initial attempt to use a black-box engine was rejected by Yosys. Explicit unconstrained outputs made the check executable. Induction passed. Covers for empty, valid 24-bit and overlength host frames completed at steps 6, 53 and 55. These cover traces do not establish analog CDC behavior.
