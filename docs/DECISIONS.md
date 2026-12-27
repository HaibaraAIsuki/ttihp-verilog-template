# Decision record

> Historical planning record from 2 December 2026. For the merged design see [V9](V9.md), the [programming guide](Programming.md) and the [engine ISA](Engine.md).

## Established project basis on 2026-12-02

| Basis | Authority | Consequence |
| --- | --- | --- |
| CMOS5L template main and 8x4 declaration | [Competition rules](https://www.tinytapeout.com/competitions/jane-street-tt-protocol-emulator/) | Import the upstream snapshot recorded in HANDOFF.md and change project.tiles. |
| Protocol behavior in reloadable programs | Competition challenge and owner's brief | Evaluate one common execution architecture using multiple protocol traces. |
| Formal verification as a project priority, GitHub Actions for hardening | Owner's brief | Prepare properties alongside the model and retain official workflows. |
| Planning phase with owner review | Owner's brief | A candidate advances to an accepted design after the owner reviews alternatives and evidence. |

## Decisions awaiting the owner

| ID | Choice | Evidence to bring to review |
| --- | --- | --- |
| D1 | Protocols, roles, modes, rates and fourth demonstration | Pin/cycle budgets, electrical interface and independent peer model per example. Compare JTAG, low-speed USB and 10 Mbit Ethernet. |
| D2 | Single custom sequencer, RV32I or concurrent engines | Edge traces, code size, worst-case response latency, estimated state, and mapped comparisons when prototypes exist. |
| D3 | ISA semantics, encoding, operand width, PC and timer widths | Hand-encoded loops, wait/branch boundary cases and compiler or assembler implications. |
| D4 | Single-image reload or resident images; register storage or SRAM | Example sizes, switch latency, feasible macro geometry and timing, mapped logic and routed fit. |
| D5 | Loader transport, runtime data exchange and pin map | Per-mode signal budget, host availability, safe ownership transfer and reset/reload traces. |
| D6 | Clock and sampling contract | Per-role input timing, synchronizer latency, worst-case paths and post-route timing validation plan. |

For a resolution, append the date, owner, chosen option, rationale, supporting measurements, consequences and any decision it supersedes. Carry the accepted contract into SPEC.md and ISA.md as applicable.

### 2026-12-14 — V9.2 receive alignment

The owner requested a separate candidate for shortened receive preambles with no FPGA compensation. Preserve the original wire symbols at the host port and align length and CRC on the observed delimiter. The proposed 8–15 nibble qualification range covers the measured 12 and the original 15. The interface, ISA, clock and SRAM layout are unchanged. Review the lower bound before release.

### 2026-12-18 — Keep V9.2 timing optimization on a separate branch

The owner promoted 3c671b4 to the personal fork's main branch and requested an evaluation of worst setup slack above 2 ns without functional changes. Keep RTL, ISA, SRAMs, pin behavior, clock edges and the external timing budget fixed. The candidate increases the setup repair target during global routing and repositions existing buffers on long, point-to-point output chains. Keep the ASIC operating point at 50 MHz. The optimization target guides the resizer. Post-route timing analysis still uses the same input and output delays, loading, derating, uncertainty and process corners as V9.2.

The output register bank updates on a falling edge. Several paths therefore have only half a clock period before the next active edge. Placing the first buffer closer to a complex gate limits the wire capacitance directly driven by that gate. The remaining buffers share the distance to the destination. The pass leaves the last pad driver in place and skips shared nets, clock cells and dedicated hold delays. Evaluate all three corners, electrical violations and equivalence before considering promotion.

### 2026-12-27 — V9.3 selection

The owner selected the A+B+C combination for testing and promotion to main after verification. Relative to V9.2 at 8e3a8f6, capture the four PPE write targets alongside the request, compute instruction SRAM enable in parallel with the address, and track the transmit gap with a registered bit. Keep binary route storage, issue-time group decoding, the 50 MHz operating profile and the existing external contract. The earlier five-way experiment remains separate. See [V9.3](V93.md).

### 2026-12-27 — Promote the B601 2+2 experimental design

The owner requested promotion of the measured 2+2 implementation and a hosted GDS run on the personal main branch. Select PPE0 and PPE1 for opt-in B601 operation. Keep the two standard engines, four-engine pin contract, six SRAMs, clock rate and original reset and reload requirements. Include the physical refinements of rfinal. See [implementation and risks](B601.md). This approval covers the repository and hosted build. It does not authorize a manufacturing order or further changes to the architecture. Earlier drafts exploring V9.4, V9.5 and V10 retain their research status.
