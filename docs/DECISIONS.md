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
