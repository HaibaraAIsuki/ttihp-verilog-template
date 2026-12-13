# Candidate architecture

> Historical planning record from 2 December 2026. For the merged design see [V9](V9.md), the [programming guide](Programming.md) and the [engine ISA](Engine.md).

All options below are under evaluation. Evaluate them against identical protocol traces and clock assumptions.

## Execution and storage choices

| Option | Benefit | Cost or question to measure |
| --- | --- | --- |
| Single protocol-oriented sequencer | Masked pin operations, waits and conditional branches can express timing directly. One engine makes exclusive pin ownership straightforward. | A short instruction set needs its own assembler and model. Measure the longest sample-to-drive path including fetch. |
| RV32I with memory-mapped GPIO and timer | Existing assembler and compiler, familiar data processing. A simple multicycle core is also possible. | Loads, stores and loop branches consume edge budget. A five-stage pipeline adds hazards and branch timing to verify. Compare program bytes, mapped area and worst-case cycles per edge. |
| Multiple programmable engines | Independent streams could service concurrent protocols. | Duplicate state, memory ports or arbitration; shared pins need ownership rules. Demonstrate a workload requiring overlap before taking on this cost. |
| Reload one program | Capacity follows the largest example plus its metadata. Clear load/run ownership can allow a single memory port. | Each switch needs a host transfer. Estimate stall time from image bytes, framing and measured loader throughput. |
| Keep several programs resident | Switch at a safe boundary by choosing an entry point. A single physical macro can hold several images. | Budget the sum of resident images and restrict fetches to the selected region. Prove entry validity and stale-state cleanup. Capacity gains or savings depend on available macro sizes. |

A possible data path runs from the host loader to writable instruction memory, then through PC, fetch and decode. The execution controller would coordinate register operands, ALU/shift results, a programmable timer, and parallel GPIO data, mask and output enables. Sampled pins and timer events feed conditions back into control flow. Host commands also need a way to exchange protocol payloads and status during a run. Compare a mailbox with a FIFO using burst size, maximum host response time and allowed stalls.

Evaluate 8-bit and 16-bit operands using shift loops and counter workloads. Choose instruction width from operand fields, immediates and total program bytes. Derive PC width from addressable words and timer width from the longest single wait at the candidate clock. For an SRAM option, inspect actual CMOS5L views, port timing, footprint and power connections. Compare with a small synthesized register store using the same capacity and fetch semantics.

## Protocol comparison for the first examples

| Candidate workload | Reusable operations | Main feasibility check |
| --- | --- | --- |
| UART transmit and receive | Shift, timed outputs, edge detection and timed sampling | Put synchronizer delay, baud error and worst-case branch latency on the receive sample timeline. |
| SPI controller | Clock and select outputs, shift and sample | Choose clock polarity/phase modes, first-bit setup and guaranteed high/low times. |
| I²C controller | Masked output enable, released-line readback and timeout | Budget two bidirectional lines with pull-ups. Exercise ACK/NACK, repeated START, and the agreed stretching policy. |
| JTAG controller | Drive TMS/TDI, pulse TCK, sample TDO | Generate a TAP reset and an instruction/data scan against a model. Three driven signals and one sampled signal cover the basic interface. This is the first fourth-protocol candidate to cost. |
| Low-speed USB | Timed two-line signaling, bit stuffing and CRC | Price the electrical interface, turnaround, clock tolerance and program cycles for coding and packet handling. |
| 10 Mbit Ethernet | Timed bit streams, frame handling and CRC | Specify PHY/transceiver boundary, clock recovery, frame buffering and cycles per bit. External circuitry and verification scope depend on that boundary. |

For a first paper exercise, give SPI and JTAG a controller-generated clock and evaluate them on one engine; then test that the same operations meet reactive UART RX and I²C readback deadlines. An illustrative 20 MHz engine driving 1 MHz SPI has ten engine cycles per half period. Subtract fetch, branch, drive and sample latency on each path. This arithmetic establishes a budget only.

## Host, switching and clock domains

Compare dedicated loader signals with pins multiplexed between loading and a protocol. Dedicated signals preserve host access during a run and reduce the pins left for a peer. Shared signals reclaim pins but require an explicit release and turnaround interval. Draw a pin budget for each mode, including payload exchange, before assigning pin numbers.

A candidate handover sequence is to request a stop, complete the transaction or take a documented timeout/abort, drive the protocol's defined idle state, release shared pins, clear pending timer and sample events, initialize context, validate the image and start at its entry. Define reset priority and quiescent dedicated output levels separately. Test a stalled peer, a partial download and a stop arriving on the cycle of a pin update.

Compare synchronized level sampling with an edge capture or handshake when pulses can be shorter than the sampling window. Specify minimum external pulse width and sample-to-action latency per role. Formal assumptions on sampled inputs must be matched by clock-domain-crossing review and external timing constraints.
