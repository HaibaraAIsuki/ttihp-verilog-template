# Candidate architecture

**Candidate update, 2026-12-03.** An integrated experimental PPE-1 is now the Tiny Tapeout top. The [operating instructions](../info.md) describe the current downloadable hardware. The earlier planning and receiver experiments below are retained as dated records. Release criteria and owner sign-off remain open.

All options below are under evaluation. Evaluate them against identical protocol traces and clock assumptions.

## First ASIC integration proposal · 2026-12-03

The first system to compare would run one program at a time on one engine. Full-duplex SPI still requires shifting TX and RX within each bit period. Concurrent independent protocols would require separate timing state and either bounded arbitration or additional engines. Price that extension against a specific overlapping workload.

| Block | Initial comparison point | Alternative and decision criterion |
| --- | --- | --- |
| Execution | A byte TX shifter and RX shifter, counted branches, programmable waits and masked pin updates. No deep pipeline. | Add combined shift/output operations only if separate instructions miss an edge deadline. Include taken-branch and memory latency. |
| Program store | 64 × 16 bits, one reloadable image, register storage for the first integration estimate | Compare a clocked 256 × 16 SRAM. Compile the longest example before choosing depth. Measure fetch bubbles, area and power routing. |
| Host | Dedicated synchronous serial command and payload port, budget three inputs and one output. Frame commands for reset/load, commit length, start, TX, RX, status and abort. | Shared pins save port capacity but can interrupt host access. Determine minimum clock pulse width, handshake and sustainable rate with the board host. |
| Data queues | Compare four bytes each for TX and RX with one byte each. Flag overflow and underrun. | Continuous 1 MHz SPI moves one byte per direction every 8 µs. Four free RX slots hold four arrivals. From the first arrival, service is needed before the fifth, 32 µs later. Budget host framing and simultaneous TX demand. |
| Pins | Eight bidirectional lanes with synchronized readback and registered data/enables. Budget five dedicated inputs and seven outputs left after reserving the candidate host port. | Compare fixed lane masks with a crossbar after compiling peer pin assignments. Dedicated outputs need protocol-specific idle levels. |

### Ownership and timing

At reset or reload, invalidate the image, discard pending context and release shared outputs. Accept sequential writes while stopped. Start only after the declared count matches the received count and the entry is in range. A normal stop waits for a program-defined transaction boundary. A forced abort releases drivers and reports an interrupted transfer. Plan a quiescent clock edge for changing the drive mode. Specify reset assertion and the electrical idle level for each peer before integrating the TT wrapper.

The [GPIO candidate](../../experiments/gpio/gpio_bank.v) implements this quiescent edge with synchronous controls. Reset overrides commit, releases every lane and selects open-drain mode. An inactive edge loads the next drive configuration. An active commit updates only selected lanes. Two active edges are required before consuming samples. In the ideal digital model, a stable level first captured on edge N reaches the second register at N+1. A clocked instruction can consume it at N+2. A branch followed by a separate write adds at least one more edge. Check synchronizer placement, multi-pin coherence, pad delay, reset with a stopped clock and asynchronous input timing separately.

### Memory and integration milestone

The [local mapping comparison](../PROGRESS.md#asic-area-and-gpio-experiments) includes the receiver and register store. For SRAM, the bare 128-byte and 512-byte macro rectangles occupy about 0.01524 and 0.02813 mm² respectively. Both need controller logic, power connections and placement clearance. The TT example calls its power scheme experimental. A synchronous fetch requires an explicit instruction-valid cycle on startup and after branches. Replay the UART and pulse traces with that latency before comparing the full implementations. [IHP 64 × 16 LEF](https://github.com/IHP-GmbH/IHP-Open-PDK/blob/e73adb4045731ddec21634146d536380057f6a26/ihp-sg13g2/libs.ref/sg13g2_sram/lef/RM_IHPSG13_1P_64x16_c2.lef) · [TT CMOS5L 256 × 16 example](https://github.com/TinyTapeout/ttihp-cmos5l-sram-example/tree/15ac9bc8560384d1ca7b24e5df0b7b82357d98db)

After owner review, integrate host load, one SPI mode-0 byte exchange and UART RX in the same TT wrapper. At a trial 50 MHz core and 1 MHz SCLK, each half-period has 25 cycles. Schedule first-bit setup, rising-edge capture, falling-edge drive, last-bit completion and queue stalls. Preserve the link between the captured input and the intended edge through the synchronizer. Require independent peer traces, measured worst-case edge latency, mapped area and routed setup/hold margins before expanding the implementation.

## System diagram for review

This sketch shows the single-engine candidate. Arrows denote logical transfers. Host and peer connections share the same Tiny Tapeout pin budget. Physical pin numbers, bus widths, storage technology and clock rate remain open.

```mermaid
flowchart TB
    host["Board host · programs and payloads"]
    subgraph chip["PPE-1 · candidate digital logic"]
        port["Host interface and loader"]
        store["Writable program store"]
        control["Reset, image validity and run control"]
        core["PC, decode, registers, ALU and shifter"]
        timer["Cycle timer"]
        sense["Input synchronization and sampling"]
        drive["Masked output data and enables"]
        port -->|program writes| store
        port -->|load, start, stop| control
        port <-->|payload and status| core
        control -->|fetch permission| core
        control -->|idle or release| drive
        core <-->|address and instruction| store
        core <-->|arm and expiry| timer
        sense -->|sample or event| core
        core -->|pin update| drive
    end
    host <--> port
    drive --> bus["Board connection to protocol peer"]
    bus --> sense
```

The board supplies clock and reset. The protocol connection may include external pull-ups for I²C or level translation where required. Within the wrapper, sample from ui_in or uio_in, drive uo_out or uio_out, and use uio_oe for bidirectional pins. A released I²C line must be observed through uio_in. Dedicated outputs need a defined idle level because they lack an output enable.

### First timing exercise

Trace an I²C controller receiving ACK after transmitting a byte. With SCL low, release SDA. Release SCL, wait for observed SCL high with a bounded timeout, sample SDA during the high interval, then pull SCL low. Record the cycle of each drive, observation and branch. Include the external rise time and input synchronization delay. Repeat with NACK, a peer holding SCL low and reset during the wait. Check that the engine never drives either line high and that a timeout leaves the bus drivers in the specified safe state.

Compare the resulting instruction sequence with a UART receive sample and an SPI shift. If the required response is too slow, compare combining a sample and shift in one instruction with reducing the target bus rate. Carry the measured or modeled cycle counts into the ISA review.

### Sampling experiment and FPGA prototype

The [comparison circuit](../../experiments/sampling/sample_compare.v) accepts one synchronous event per rising edge. Its two-cycle delay models time spent reaching a later read instruction. Actual instruction latency remains open. For one event, the following values are present immediately before each edge.

| Edge | Event | Short data pulse | Held data pulse | Action |
| --- | --- | --- | --- | --- |
| N | 1 | 1 | 1 | Capture the event and its data together. |
| N+1 | 0 | 1 | 1 | Advance both through the pipeline. |
| N+2 | 0 | 0 | 1 | Publish captured and current data as a pair. |

The short pulse yields (1, 0) and the held pulse yields (1, 1). For the ACK exercise, compare a programmed sample during SCL high with a later software read. The observation point must fall inside the SDA validity window after accounting for line rise time and synchronization. The experiment starts after synchronization and assumes the two signals are aligned. It leaves capture buffering and event semantics open.

For an initial ACZ702 demonstration, a board wrapper could generate both pulses internally and hold the comparison on the PL LED. Check the clock, LED polarity and I/O voltage against the V2.2 integrated board before writing XDC constraints. Build for xc7z010clg400-1, check routed timing, then load the bitstream into volatile PL configuration over JTAG.

For the full prototype, share the execution RTL across a Zynq wrapper and a Tiny Tapeout wrapper. Keep device-specific clock, I/O and memory implementations outside the shared core. Match memory read latency, write behavior and reset validity across targets. After configuring the PL once, demonstrate changing protocols by loading new instructions through the proposed host interface. An Arm host is optional. Track FPGA timing and IHP area and timing separately.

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
