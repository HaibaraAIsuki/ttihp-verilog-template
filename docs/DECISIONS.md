# Decision record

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

## Reversible candidates tested on 2026-12-03

The owner authorized a timed design and FPGA iteration session and publishing a separate development branch. Production approval of D1–D6 remains open. Candidate 1 uses a single sequencer with 64 writable 16-bit words. Candidate 2 adds an input-conditioned branch and explicit fault to complete I²C STOP on NACK. Candidate 3 adds two two-byte queues to exchange bytes while the engine runs. All three retain the same four protocol lanes. Prototype JTAG uses the controller role. UART, SPI and I²C roles are defined per example.

ROM-only selectors would prevent adding a completely new protocol. An RV32I engine would allow general-purpose C code but requires timing and I/O support to provide the same pin-edge contract. The current choice favors counting instructions between edges. A second engine would permit concurrent independent waveforms at additional state and scheduling cost. We have not measured an RV32I or dual-engine implementation here.

- V4a replaced the flip-flop store with a 256-word IHP macro and added guarded resident program windows. V4b added PARK and firmware-selected stop points to enable bounded recovery without deleting all programs. V4c added an optional upload checksum and per-lane input qualification. They are evaluated candidates. The owner has not approved a permanent ISA, pin allocation, memory or final competition entry.

- V4d retains the instruction encoding and adds a clocked data hold when releasing an output. The guard has a measured project-pin timing improvement. Moving the SRAM to an on-grid location closed capacitance and slew at all three analyzed corners without a new cell-strength hook. The owner still decides whether to adopt this production configuration.

- V5 retains the software interface and skips repeated SRAM reads on held words. It improves estimated active power on long waits and UART, with a small idle-power cost in the newly routed design. The owner has not signed off the ISA or an official competition submission. See the [power study](POWER.md).

## Owner selection on 2026-12-03 (Shanghai)

The owner selected V6 as the preferred competition candidate, contingent on meeting the same acceptance checks as V5. Preserve V5 as the fallback. V6 allows a program to transfer the last received byte to the serializer in one instruction. This enables autonomous UART echo and I²C-to-UART reporting. The first V6 route had a single slow-corner SRAM output capacitance violation. It is not eligible until a corrected route passes. This decision covers the V6 instruction extension and the relative priority of the two prototypes. It does not authorize a final entry or imply general electrical qualification.
