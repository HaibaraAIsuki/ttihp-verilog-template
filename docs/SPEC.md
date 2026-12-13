# PPE-1 draft specification

> Historical planning record from 2 December 2026. For the merged design see [V9](V9.md), the [programming guide](Programming.md) and the [engine ISA](Engine.md).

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

## Open requirements

Agree on host transport and payload buffering, role and minimum useful rate per protocol, fourth protocol, clock target, program size and switch latency. Define how a peer perceives an interrupted transaction. The template's 20 ns flow constraint and zero clock_hz metadata are inherited defaults. See the [architecture alternatives](ARCHITECTURE.md) for experiments to resolve these questions.
