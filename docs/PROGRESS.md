# Engineering progress

### 2026-12-31 — B601 full75c hosted GDS trial

The owner requested a separate GitHub Actions build of [full75c](../physical22/README.md) based on dfb5fd8fce32ade8bfa47c5986baa6f68d4ccb90. AI prepared the physical changes, compared the local evidence and assembled the branch. Independent human review and hosted results remain pending. This trial leaves RTL, tests, pin allocation and the official workflows unchanged.

The local run used `bash scripts/trialrun.sh full75c scripts/front70.py full75c t75c 64 --continue` and `CHECK_PAIR=1 bash scripts/assess2.sh full75c core` in the experiment workspace. Routing DRC, LVS, antenna and electrical errors were zero. All 10 local prechecks and 8 gate tests passed. The final DEF SHA-256 was `9d9575842430cd7d960d478c7b24de1881612dd15f1950f5d17327069494a577`.

Checked the 81 packaged project inputs against the run manifest before updating the offline comparison and notes. Ran `python3 -IB physical22/check.py runs/wokwi/final` on the local output, `sha256sum --quiet -c MANIFEST.sha256` and `sha256sum --quiet -c SHA256SUMS` on the staged tree. Confirm the hosted output independently before using the local figures for that build.

### 2026-12-27 — Main integration of 2+2 B601 from V9.3 ABC

The owner requested integration and a new hosted Tiny Tapeout GDS run. Baseline cc316b64d2b71048ace906a7afad8c0a56368976, [design and local results](B601.md), [physical plan](../physical22/README.md). The prior 2+2 physical experiments included a coarse layout with off-grid hotspots, a fine layout with detours and slew/capacitance failures, and a further repair with 1.246 fF excess capacitance. The final two-driver correction passed the three electrical views. It remains sensitive to changes in parasitics. Use the actual hosted artifacts to evaluate reproducibility before treating any local margin as a hosted result.

Ran make -C test check-b601-image, make GATES=no and make GATES=yes in separate test directories, and python -m cocotb_tools.check_results results.xml for each simulation. Eight tests passed in RTL and on the local rfinal functional netlist, including b601_pair. The new case rejected 0, 1, 3 and 4 enhanced engines in separate controls. Both archived MAC pin digests matched in python3 -IB test/smoke.py. The controller handover test python3 -IB check.py passed the two campaigns on the integrated RTL. The archived TT tool generated the expected merged configuration. A private LibreLane replay of Project.Isolate reproduced the original calibrated DEF and ODB. The three incremental global route checks were legal. The final detailed route replay matched the prior final placement, database and gate netlist. Checked the reference with python3 -IB physical22/check.py on the local final folder.

AI implemented and tested the integration, prepared the local analysis and recorded risk boundaries. The owner selected the candidate. Independent technical review is pending. The original workflow files are retained. Hosted test, GDS, precheck, gate and viewer outcomes belong to the exact push run. No physical submission or silicon qualification is claimed.

> Historical planning record from 2 December 2026. For the merged design see [V9](V9.md), the [programming guide](Programming.md) and the [engine ISA](Engine.md).

## Initialization · 2026-12-02

Input snapshot and local Git state are recorded in [HANDOFF.md](../HANDOFF.md). Status is requirements and architecture planning.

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

## PPE-1 verification backlog

| Milestone | Evidence needed | Status |
| --- | --- | --- |
| ISA, PC and fetch | Compare retirement with an executable model. Prove PC/fetch bounds on fall-through, branch, invalid entry and partial load. | Planned |
| Reset, switching and GPIO | Start from unconstrained volatile state. Prove safe drive enables, masked updates, open-drain behavior, safe handover and exclusion of fetch during incomplete load. Cover a reachable load/run/switch path. | Planned |
| Timer | Prove cycle count, expiry pulse and reset/cancel priority for zero, one and maximum count once semantics are selected. | Planned |
| Protocol RTL tests | Peer models and constrained-random stimulus with seeds for jitter, stalls, NACK, reset mid-transfer and other role-specific errors. | Planned |
| Synthesis and physical closure | IHP mapped area and macro footprint, TT placement/routing and timing reports, gate-level simulation, GDS and precheck artifacts from the same revision. | Planned |

There is no PPE-1 RTL, assembler or protocol program at handoff. No PPE-1 simulation, proof, synthesis, gate-level test, GDS or precheck result is available.

## First phase deliverables

- [ ] Define role, rate, pins, electrical dependencies and acceptance trace for each candidate protocol.
- [ ] Count bytes and worst-case cycles for transmit, reactive sampling, timeout and handover paths. Compare single-image reload time with resident-image switching.
- [ ] Compare actual CMOS5L memory candidates with a small register-store baseline. List required physical/timing views and clock margins before sizing the core.
- [ ] Review the architectural and ISA options with the owner and record resolutions in DECISIONS.md.
- [ ] After review, exercise a minimal loader-to-pin path against a reference trace; add the first reset, bounds and GPIO properties. Record results with assumptions and revision.

### 2026-12-14 — V9.2 local candidate

Baseline 4368b78 returned flags 0xC on the three-nibble-short frame at both speeds. AI assisted with RX alignment, public-pin regression and documentation. In a clean copy of src and test, ran make in test followed by python -m cocotb_tools.check_results results.xml with Icarus Verilog 12.0 and cocotb 2.1.0. All seven RTL tests passed, including the 141-nibble frame at both rates. Hosted implementation, board results and human release review are separate checks.

### 2026-12-14 — V9.2 cable test and physical iteration

On 28da026, two complete sessions on a Raspberry Pi 4B and an ACZ702 PL port matched 20,480 sequential replies and 124 burst replies per speed. The FPGA used the candidate top with portable RAM, a separate four-bank lab host and an RGMII adapter with no prefix restoration. At 10 Mbit/s all 20,480 sequential requests had a reduced prefix. A minimum frame gave 141 nibbles at both the adapter input and the host. At 100 Mbit/s the corresponding count was 144. A one-bit corruption after PHY reception produced flag 0x4 and suppressed the reply. Each subsequent valid frame passed. These finite measurements used the lab partner and do not qualify silicon or saturated throughput.

An additional reverse-order session stopped when a multi-register counter read crossed a frame boundary. A controlled extra frame reproduced the mixed count at both speeds. The Pi now checks the frame counters bracketing each read and retries unstable reads at most three times. The two complete sessions exclude that partial run. The lab bitstream and DUT were unchanged.

A local extracted run on 28da026 stopped on one fanout violation in all three corners. Four antenna diodes added to the five functional loads of CRC polynomial bit 11 exceeded the eight-load limit. The implementation step now isolates a remote group of three or four sinks when a register branch crosses a vertical gap of at least 200 µm and meets the load and cell checks. The plan added one buffer. No RTL, test or signoff limits changed. Physical and official results must be checked against the new commit.

### 2026-12-18 — V9.2 setup study

The main branch was fast-forwarded to the previously validated 3c671b4. The timing work is confined to codex/ppe1-v9.2-setup. The baseline was +0.963682 ns worst setup and +0.104905 ns worst hold at a 20 ns clock period.

Local trials resumed from the same placement before the first changed repair step. A 2.6 ns global-routing setup repair target produced the original DEF. A 3.2 ns target gave +1.608 ns extracted setup. At 3.8 ns the first implementation reached +2.207 ns with two fanout violations. A separate trial tightening the earlier placement target to 3.3 ns failed hold. Those trials were rejected.

The selected trial retained the original placement target. It used a 3.8 ns global-routing repair target plus placement of 23 existing buffers on ten output chains. The buffer move alone preserved the post-isolation netlist. Local routed results were +2.417393 ns worst setup, +0.088105 ns worst hold and 523,897 µm² of standard cells. The electrical checks passed. A Yosys SAT comparison against the V9.2 routed design found equal digital functions for the top outputs and every input of 3,023 flip-flops and six SRAMs, given identical inputs and arbitrary shared state outputs. A negative control forcing a pad enable low failed as intended. Timing, analog behavior and internal SRAM behavior are outside that Boolean comparison. The branch push runs a fresh full flow. Use the GitHub checks for the exact commit when assessing hosted results.

AI assisted with path analysis, physical experiments, verification scripts and this record. Owner review of the optimization is pending.

### 2026-12-27 — V9.3 A+B+C

Started a separate worktree from 8e3a8f66043337175d456f6d170028d4cef9f36b. Restored src/owned.v from 46ecc40a, src/ppe_engine.v from 03bda790 and src/mac.v from 45f7b94d. The V9.2 router and the original ARM/FIRE comparisons are preserved. The existing main interface and clock budgets remain unchanged. Reference input hashes follow the updated source. Digital golden observations are unchanged.

Run python3 -IB test/smoke.py, make -B in test, python -m cocotb_tools.check_results results.xml there, and [the ABC comparison suite](V93.md#verification). The branch and main builds should use the same tested Git object. AI prepared the RTL and tests. Hardware operation at a higher frequency requires independent evaluation.

The first functional run passed the two archived MAC traces, seven cocotb cases, launch checks, A+B+C suite and all five deliberate faults. The mailbox proof initially tried to execute the run directory because the shell exported ABC. Removing that variable restored the solver. The unmodified mailbox proof and covers passed. With seeds 930026 and 930027, the CPU comparison matched 624 MMIO transactions and 119,564 pin-edge samples. These checks cover digital behavior under the stated assumptions.
