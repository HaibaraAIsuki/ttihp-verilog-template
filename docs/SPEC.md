# PPE-1 candidate specification

The competition target is a programmable digital protocol emulator on IHP CMOS5L. The integrated V6 evaluation uses the official Tiny Tapeout Verilog interface, an 8 × 4 tile footprint, one execution engine and a writable 256 × 16 instruction SRAM. The owner selected V6 as the lead candidate, with V5 held in reserve. Production choices await human review.

## What a user can program

| Program | Intended use at 50 MHz | Limit of the example |
|---|---|---|
| UART | 8N1 TX or RX at 9,600 and 115,200 baud, re-arming receiver and an independent streaming mode | One role at a time, no modem signals, parity or automatic retransmission. Stream RX needs timely host service. |
| SPI | Eight-bit, MSB-first, full-duplex controller transfers. Modes 0–3 at 1 MHz. A separate program serves as a peripheral. | Peripheral SCK and CS must meet the documented input timing. A peer can clock too fast for an edge-polled program. |
| I²C | Single-controller 7-bit write and repeated-START register read, targeting 100 and 400 kHz. Separate one-byte target programs. | Open-drain lines and external pull-ups. Digital tests cover ACK/NACK, stretch and stuck lines. No multi-controller arbitration, ten-bit addressing or electrical compliance claim. |
| JTAG | Controller drives TCK, TMS and TDI and samples TDO. Scan IR and DR, exit to idle, or stream a 32-bit IDCODE with a dedicated program. | Program assumes a known chain/IR width and a target meeting the sampling contract. The ASIC contains no JTAG-specific hardware. |
| Autonomous programs | UART echo and I²C register read followed by UART transmit. One extra instruction transfers the received byte to the transmit shift register. | The sequencer executes one instruction at a time. The two protocol phases in the sensor bridge are sequential. |
| Additional workloads | Pulse-width decoding and standard-speed 1-Wire single-device READ ROM with host-side CRC-8 | The 1-Wire program does not discover a multi-drop bus, power a parasitic load or read a temperature. |

A program may contain arbitrary bounded waits, conditional branches on observed levels, masked GPIO updates, counted loops and one-level subroutines. New waveforms are software changes. The host may retain multiple programs at once. One selected program executes at any instant.

## Acceptance evidence

A functional claim requires a trace decoded by an independent peer. A rate claim requires a stated system clock, edge placement and tolerance. ASIC timing claims require extracted timing; FPGA implementation reports and simulated tick counts are reported separately. Evidence and remaining limits are in [verification](../verification/README.md), the [progress record](PROGRESS.md) and [physical notes](PHYSICAL.md).

The digital wrapper exposes eight dedicated inputs, eight dedicated outputs, eight bidirectional signals, clock, active-low reset and ena. PPE-1 currently uses five dedicated host control inputs, eight output readback bits and four bidirectional lanes. There are no analog pins. Control flops are initialized by reset; resetting or losing selection revokes the program. Stable external idle levels, board voltage, pull-up resistance, clock frequency and host service time are application requirements.

## Competition boundary

The [Tiny Tapeout competition rules](https://www.tinytapeout.com/competitions/jane-street-tt-protocol-emulator/) specify the open-source entry, IHP process, area, public repository, passing GDS/precheck, programming tools, demonstrations and verification write-up. The deadline is January 18, 2027. The [organizer's FAQ](https://blog.janestreet.com/protocol-emulator-asic-competition/) recommends gate simulation. It sets no universal clock rate. AI assistance must be described. Eligibility, prize selection and final submission are separate from technical checks.

See the [original specification and alternatives](history/early-SPEC.md) for the planning history.
