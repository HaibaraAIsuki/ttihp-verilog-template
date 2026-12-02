# Architecture and trade-offs

## One transaction through the chip

1. A slow host serial interface samples CS_n, clock and data in the system-clock domain. It accepts only complete 24-bit frames observed after an idle CS_n. Malformed frames fault the sequencer.
2. Each APPEND commits one 16-bit word to SRAM and advances a validity frontier. The optional image CRC accumulates in upload order. A bad seal invalidates the image, including after recovery from fault.
3. WINDOW selects an inclusive range and clears the execution context, queue contents, pin settings and status. START requires a matching nonzero loaded length. Fetches and control targets are range checked against the window and the committed length.
4. The SRAM has a registered read output. At an active edge it samples the next address while the engine executes the current word. While the address stays on the same instruction, V5 and V6 disable the memory port and the SRAM output holds the previously fetched word. The preceding candidate reread its own address every clock. At START the memory receives the entry address. Conditional branches select the next address without a fixed pipeline bubble.
5. A masked digital bank performs pin updates. Two synchronizer stages observe external inputs. A selectable four-consecutive-sample filter follows them. It is bypassed per lane by default. Received bits enter an 8-bit shift register. TX and RX queues each hold two bytes. In V6 one instruction can copy RX to TX for an autonomous reply.
6. END releases the pins, publishes RX and reports completion. CHECKPOINT may end at a firmware-defined safe boundary after a stop request. PARK is an immediate recovery path and keeps the resident image. External peers may require separate resynchronization after a forced stop.

The [host protocol and instruction table](ISA.md) specify observable behavior. No dedicated UART, SPI, I²C, JTAG or 1-Wire decoder is synthesized into the ASIC. The programmable-logic fixture contains independent responders and a logic analyzer. Those are test equipment and are excluded from the submission netlist.

## Choices compared

| Choice | Evidence for this candidate | Alternative and remaining cost |
|---|---|---|
| Small custom sequencer | Timed I/O, shift operations and conditional control yield short, countable pin traces. A 1-Wire ROM read was added after earlier hardware was frozen. | RV32I offers general software tools and broader computation. It would also need predictable I/O and timing. No measured RV32I comparison is claimed. |
| One engine and four lanes | Multiple images share all resources. The four main protocol families fit without protocol-specific control logic. Four lanes cover SPI/JTAG. | More lanes or parallel engines would permit overlapping links. Their route, state and verification costs are unmeasured. |
| Writable 256-word SRAM | Four times the word capacity of the flop-store candidates. A registered SRAM read remains compatible with the pin schedule. Choose bounded resident programs by command. | The 64-word register implementation simplifies physical integration. Reload time rises with program size. SRAM needs a power-grid integration step, macro timing views and separate layout checks. |
| Small queues | Two entries each permit overlapped host traffic with bounded service latency. Errors are observable. Formal tests check order and simultaneous operations. | Deep FIFOs absorb longer pauses while consuming more storage. They cannot compensate for indefinitely inadequate host bandwidth. |
| Filtering and seal | Per-lane qualification reduces false edges from short digital glitches. The upload CRC detects accidental changes that preserve frame count. | Filtered inputs cost three observation clocks; seal uses a 16-bit CRC and a host frame. Use the bypass for timing-critical clean inputs. CRC is not authentication. |

At the minimum host timing used by the reference driver, a 24-bit frame is 52 bus-level dwells plus one readback guard. At four engine clocks per dwell and 50 MHz this is 4.24 µs per command, excluding software and readback. Replacing 150 program words costs at least 636 µs in APPEND traffic alone; changing WINDOW needs one command and retains the image. Both paths also need the chosen modes, payload and START. USB debug overhead is separate.

The [historical proposal](history/early-ARCHITECTURE.md) records the earlier CPU, SRAM and scheduling alternatives. The [decision log](DECISIONS.md) separates tested choices from owner approval.
