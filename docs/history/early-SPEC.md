# PPE-1 draft specification

**Candidate update, 2026-12-03.** An integrated experimental PPE-1 is now the Tiny Tapeout top. The [operating instructions](../info.md) describe the current downloadable hardware. The earlier planning and receiver experiments below are retained as dated records. Release criteria and owner sign-off remain open.

Status on 2026-12-02 — requirements analysis. PPE-1 is the working name. A host should be able to load a new protocol after manufacture and demonstrate it with the same silicon.

## Competition envelope

| Item | Design or submission constraint |
| --- | --- |
| Process and size | Use the official CMOS5L IHP 130 nm flow. Set project.tiles to 8x4. The 32 tiles occupy about 1 mm² nominally. The organizer's estimate of roughly 1,000 logic cells per tile is for initial budgeting. |
| Interface | Eight input-only, eight output-only and eight bidirectional digital pins, plus clk and active-low rst_n. The TT wrapper also exposes ena. Only the bidirectional group exposes per-pin output enables. The board uses 3.3 V I/O. External pull-ups, level shifting or transceivers can go on a Pmod. |
| Memory and power | Writable program storage is needed for the proposed engine. IHP permits multiple SRAM macros within the footprint subject to precheck. Reselection after power loss requires reloading the program. |
| Timing | Entrants choose the operating rate. A board clock of 60 MHz is an example. Pad and mux delay estimates need margin. Document the clock at which each example works. |
| Protocols | Start with UART, SPI and I²C. Four demonstrated protocols are a PPE-1 goal. Concurrent operation and dual roles are optional. |
| Submission | By 2027-01-18, provide a public open-source repository with RTL, tests, passing TT GDS and precheck, architecture and ISA documentation, programming tools, example programs and a verification write-up. Describe AI use. Gate-level simulation is strongly recommended. |

Sources checked 2026-12-02. [Tiny Tapeout competition](https://www.tinytapeout.com/competitions/jane-street-tt-protocol-emulator/) · [Jane Street rules and FAQ](https://blog.janestreet.com/protocol-emulator-asic-competition/)

## Project acceptance criteria for design review

| Capability | Observable evidence to produce |
| --- | --- |
| Reprogramming | Demonstrate host load, start, data exchange, stop and reload. Run two different programs in succession and recover from reset halfway through a load. Repeat after loss of all volatile state. |
| Protocol timing | For each approved role, publish the clock, supported modes, rates and tolerances. Match program-generated pin traces against an independent protocol peer. Include timeout and malformed-input cases where applicable. |
| GPIO safety | Apply a mask without disturbing unrelated pins. Specify when data and enable change. For I²C each bus driver only pulls low or releases. Read observed SCL after release to account for a stretching peer if stretching is in scope. |
| Deterministic execution | Count cycles including memory access, branch paths, timer boundaries, sampling latency and pin updates. For asynchronous input, separate digital latency assumptions from metastability and board-level timing analysis. |
| Safe handover | Specify normal completion and forced abort separately. Define idle levels, output enables, pending samples, timer events, register context, image validity and restart address for each path. |
| Physical and verification evidence | Preserve simulation results, formal assumptions and proof outcomes, mapped area, timing, gate-level results and the TT build/precheck artifacts for the submitted revision. |

## First release proposal · 2026-12-03

Evaluate one active protocol at a time. The proposed host library covers four standard protocols and one custom pulse-width example. The latter tests whether a user can add a protocol after the hardware and ISA are frozen. Roles, rates, number of engines, image count and memory capacity remain subject to owner review.

| Program family | Proposed operating point | Peer signals, excluding the host | Acceptance trace |
| --- | --- | --- | --- |
| UART | 8N1 at 9,600 and 115,200 baud. Test TX and RX separately before considering concurrent TX/RX. | TX out, RX in | Independent peer decodes all byte values. Receive back-to-back frames across start phases. Reject a bad stop bit and resynchronize. |
| SPI controller | 1 MHz, 8 bits MSB first, one chip select, modes 0–3 | SCLK, CS and MOSI out, MISO in | Exchange distinct TX and RX streams in the same transfer. Check first and last bits, edge polarity, phase and select timing. Abort mid-word and return to idle. |
| I²C single controller | 7-bit addressing, Standard-mode up to 100 kHz, then Fast-mode up to 400 kHz | SDA and SCL bidirectional, each with a pull-up | Write, repeated START, read and STOP. Test address/data NACK, stretching, stuck-low timeout and release of both drivers. |
| JTAG controller | 1 MHz TCK, basic TAP reset and IR/DR scans | TCK, TMS and TDI out, TDO in | Compare TAP states and shifted bits against an independent model, including a non-byte-aligned scan and final-bit exit. Use a separate peer on GPIO. |
| Custom pulse receiver | Two disjoint pulse-width ranges chosen after input latency is modeled | One input | Classify pulses at both limits of each range, flag invalid widths and assemble a byte. Load it without changing the FPGA bitstream. |

These are program families. Separate binaries for roles or modes are possible. Start by sizing a reloadable region for the largest compiled image, including alignment and validity metadata. Compare with storing all four standard programs at once, using the sum of aligned sizes and per-image metadata. Round both budgets to realizable memory configurations. Count payload buffers separately. Measure switch latency from stop request to first legal output, including transfer and image validation. A two-bit index could select a host image or a resident entry.

### Cycle budgets

At an illustrative 50 MHz core clock, a cycle is 20 ns. UART at 115,200 baud allows about 434 cycles per bit. Account for phase error accumulated through the stop bit. At 1 MHz and 50% duty, SPI and JTAG allow 25 cycles between edges. Include fetch, branch, input synchronization, pin delay and peer setup/hold in the worst path.

At 400 kHz, one I²C period is 125 cycles. Fast-mode requires at least 1.3 µs low and 0.6 µs high at the bus, equivalent to 65 and 30 cycles. A symmetric 400 kHz clock falls short of the low minimum. Budget transitions, stretching and readback separately. Verify high time from observed SCL and measure the actual rate on the bus. [NXP UM10204, timing characteristics](https://www.nxp.com/docs/en/user-guide/UM10204.pdf)

## Verification plan

| Stage | Stimulus and checks | Exit evidence |
| --- | --- | --- |
| Programming tools and reference model | Hand-check encodings and traces. Compare PC, registers, timer and pin effects at instruction retirement. Reject invalid operands and out-of-range labels. | Golden vectors and agreement with RTL, including taken and untaken branches. |
| RTL and independent peers | Exercise every row above. Sweep external phase, valid pulse widths, payload patterns and host stall lengths. Inject errors, reset and stop at event boundaries. | Zero unexplained payload or timing mismatches in the declared operating range. Record coverage, seeds, failing traces and regressions. |
| Formal | Start from arbitrary volatile state. Check fetch bounds and image completeness, mask preservation, open-drain safety, timer zero/one/max, abort and reset priority. Cover load, run, timeout and switch. | Property-by-property results, assumptions and bounds. Report unbounded proofs, bounded passes and unresolved cases separately. Test reachability to expose vacuous assumptions. |
| Reload and data flow | Test all 12 ordered switches between distinct standard programs, interrupted loads, invalid entries, reset during transfer and host backpressure. | No stale pin drive or pending event after handover. Exact byte counts within buffering limits and explicit overflow/timeout status beyond them. |
| ACZ702 hardware | Verify V2.2 constraints and routed timing. Configure PL once, reload all examples, compare pins and payloads with an independently clocked peer. Power-cycle and reload. | Bitstream and image hashes, waveform captures, measured timing, wiring and host transfer logs. Use an oscilloscope for I²C rise time. |
| Tiny Tapeout ASIC | Map to IHP, check macro fit and routing, run timing analysis, gate-level regression, GDS generation and precheck. | Same-revision artifacts, area, setup/hold margins and passing precheck. Publish limitations, tool versions and AI contributions. |

Set peer timing limits, host stall bounds, buffer sizes and timeout values before claiming a supported rate. This plan is AI-drafted for review. Executed checks are tracked in [PROGRESS.md](../PROGRESS.md).

## Open requirements

Agree on host transport and payload buffering, role and minimum useful rate per protocol, fourth protocol, clock target, program size and switch latency. Define how a peer perceives an interrupted transaction. The template's 20 ns flow constraint and zero clock_hz metadata are inherited defaults. See the [architecture alternatives](../ARCHITECTURE.md) for experiments to resolve these questions.
