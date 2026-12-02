# Selection and reset qualification

The design has two distinct obligations on a low reset or select. It must stop driving external pins, and a later selection must require a fresh upload before execution. A clock-gated reset alone could satisfy the first briefly while retaining the old running program if a low pulse came and went between clock edges.

The two-stage pipeline asynchronously clears on either low control. It shifts in ones on subsequent rising clock edges. The serial loader samples an idle chip-select before accepting a new frame. The project always masks its output enables directly from the raw controls. On the final V6 wrapper the engine's synchronous reset also uses the raw controls in addition to the last pipeline stage. Program RAM cells may retain data while power remains applied. Clearing the loaded length prevents executing those stale words. Power-up still requires an externally asserted reset.

## Versions and observed differences

| Candidate | Digital cold-reset evidence | Routed synchronizer |
| --- | --- | --- |
| Unguarded V6 LOAD | All binary initial length values clear on first sampled reset clock. A between-clock pulse can let the old drive resume. | No asynchronous qualifier |
| First guard, here in `project.v` | Captured the directed between-edge pulses. From an arbitrary binary pre-settle state, two reset clocks force zero length. Four-state cold-start GLS retained an X in one loaded-length bit. This is a known failure for that gate-simulation model. | Two genuine async clear flops plus two hold-delay cells |
| Raw-qualified guard in `../validity/raw_guard.v` | All nine length bits must be zero after the first reset clock from any initial binary state. The independent four-state startup test exercised the unknown initial registers and a real reload. | Two genuine async clear flops plus one hold-delay cell |

The frozen raw-qualified source SHA-256 is `da73fd4e05c50aca8ed6edb9781bfd35f3a6db2ea08947bf755b1a98130a4938`. Its V6 engine SHA-256 is `fb26ee0471b2079c695949da9a45830f387996b7f8be6564b8a6b1d7e2643dae`. Full source and routed netlist hashes for all three candidates are in `../../formal/routed-results.json`.

## Proofs that ran

- `run_formal.py` ran the real wrapper and V6 core with the portable synchronous RAM and an unconstrained sequence of host pins, select, reset, and clock levels. The only environmental assumption was a sampled low select or reset at startup. The proof used a 12-step base case and successful temporal induction. An independent saturating counter checks that two positive clock edges with raw selection high qualify the device. It checks immediate raw pin isolation in digital time, image/context invalidation at the first disabled clock, and no drive/running state before an admissible APPEND. Five reachable covers include low-high pulses entirely inside one stable clock level for each raw control. No clock progress fairness or opt-in host traffic is assumed.
- Replacing the qualifier with a single stage or removing its asynchronous clear caused a genuine bounded assertion failure in both RTL wrappers. An early induction attempt exposed an undriven verification-only alias of APPEND. The final monitor derives eligibility independently from the real host pins, status and observed loaded length. The runner rejects undriven wires. The final repeated proofs and negative controls use that corrected monitor.
- `compare_raw.py` compared all 235 state updates and digital outputs (including all SRAM pins) from the two wrappers. They agree whenever raw selection is high or the second stage is clear. Both actual asynchronous transitions enforce that condition even from an independently chosen binary pre-settle state. A SAT witness shows the excluded case can matter at the very first clock if both stages are artificially left high during raw reset.
- `../../formal/routed_equivalence.py` models the real Liberty functions, positive clock and the two actual async clear stages. It compares both their active-low-normalized reset sources and their state after an event without a clock. Every other flop necessarily holds on that event. It also compares complete clocked next state, public pins, SRAM controls and all non-BIST/BIST macro inputs. The memory's 16 output bits are a shared free input for this transition check. The separate relation permits independent initial state and stale unoccupied FIFO bytes. The exact checker detected all five injected errors, including a changed asynchronous reset and a changed asynchronously cleared value.
- `prove_cold.py` uses both actual routed and source transition functions. With arbitrary independent binary starting values and stable low raw reset, it queries nonzero length after one, two, and three clocks. The independent initial-length-difference witness is satisfiable. On the final raw-qualified route all three nonzero queries were unsatisfiable. This two-state statement is accompanied by a separate four-state GLS result.
- The nominal directed Verilog bench in `pulse_tb.sv` covers 56 combinations of raw control, phase, and width. Raw RTL alone is insufficient for physical minimum-width or metastability claims.

## Extracted physical characterization

At 50 MHz the final raw-qualified design's synchronizer cells are 12.96 µm apart measured between DEF placement origins. The first Q connects only through one physical hold buffer to the second D. Its actual routed clock tree drives both flops from the same leaf. Both have asynchronous clear in the library. The source's ASYNC_REG attribute was not present as a physical placement directive in the mapped data examined. The chain was inspected in the resulting netlist and DEF. Recheck these properties after any flow or placement change.

| Extracted process corner | Interstage setup slack (ns) | Hold slack (ns) | Calculated minimum low pulse at project pins (ns) | Longest raw disable-to-OE fall (ns) |
| --- | ---: | ---: | ---: | ---: |
| Fast, 1.32 V, −40 °C | 19.303 | 0.107 | 0.125 | 0.904 |
| Typical, 1.20 V, 25 °C | 19.080 | 0.285 | 0.169 | 1.341 |
| Slow, 1.08 V, 125 °C | 18.676 | 0.604 | 0.281 | 2.182 |

`check_route.py` reads the original placed netlist, DEF, SDC, SPEF and each corner's three timing libraries. The low-pulse estimate interpolates the real flip-flop Liberty RESET_B pulse width at the extracted worst falling slew and adds the difference between latest assertion and earliest deassertion delays. The other raw control is fixed high while measuring each path. The table uses the maximum over both controls and both reset pins. OE fall covers the four implemented lanes at the project boundary. The raw reports, every input/corner combination, library width tables, and hashes are preserved in `first-route.json` and `raw-route.json`.

These are static estimates under the project's modeled input slew and loading. They omit carrier routing, physical pads, power-ramp behavior, simultaneous noise and analog metastability. No MTBF is claimed. Recovery/removal timing is conditional on the input phase in the SDC. **The host should hold reset or deselect low for at least two full clock periods with stable supplies.** After deassertion allow the two qualification clocks, then present a stable idle serial select before the first frame. The timing study does not qualify arbitrarily short external pulses or claim externally instantaneous OE.

## Reproduction

Run from the repository root with Yosys/SymbiYosys and the original physical build environment available. Store generated witnesses outside version control.

```sh
python3 experiments/reset_guard/run_formal.py experiments/validity/raw_guard.v runs/engine/raw-guard-controls
python3 experiments/reset_guard/compare_raw.py runs/engine/raw-source-equivalence
python3 formal/routed_equivalence.py --physical "$PHYSICAL_RAW" --lib "$STD_TYP_LIB" --output "$PROOF" --negative
python3 experiments/reset_guard/prove_cold.py "$PROOF"
python3 experiments/reset_guard/check_route.py "$PHYSICAL_RAW" runs/engine/guard-phys/raw
```
