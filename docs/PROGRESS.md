# Engineering progress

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
