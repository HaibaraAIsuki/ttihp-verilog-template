# A loadable protocol engine for four wires

A user loads a 16-bit program into PPE-1 and selects which part to run. The same four pins can act as a UART, an SPI port, an open-drain I²C bus or a JTAG controller. There is one sequencer. The order, spacing and direction of its pin operations come from writable memory. The V6 receive-to-transmit instruction makes a returned byte immediately available to a different protocol.

## Try the sensor report

[The sensor program](../programs/sensor_uart.ppe) uses lanes 0 and 1 for I²C. The host supplies a register number and starts the program. The engine sends the register number, issues a repeated START, reads one byte and finishes the bus transaction. It then sends that byte at 115,200 baud on lane 2. A NACK or a permanently low final SDA produces a fault and no UART report. The FPGA fixture supplies the sensor and independently decodes the UART output. There is no host command between the read and transmission. The [workbench](../programs/workbench/README.md) lets a reader repeat the operation locally or change the incoming sensor value.

Loading the [253-word showcase](../programs/showcase/) takes one upload. Seven guarded entry ranges fit in 256 words. The host can run a UART receiver, SPI exchange, I²C register transaction or JTAG scan, recover a stuck I²C bus, read a single-drop 1-Wire ROM or scan a JTAG IDCODE. Single-drop 1-Wire was added as a software exercise after the original four roles. The host checks the returned ROM CRC. Each program has an explicit bus role and timing budget.

## What changed during testing

* **I²C completion.** An early program signaled DONE when the engine released SDA. A device could still be holding the physical line low. A digital clamp exposed the false completion on the FPGA. Revised firmware waits for observed SDA high and the bus-free interval. A permanently low line now times out. The [RC experiments](RESULTS.md) cover discrete rise delays and thresholds.
* **Waiting for the wire.** Reading the same SRAM address on every tick of a UART bit delay wasted memory accesses. V5 suppresses repeated reads of an already fetched instruction. Matched post-route activity estimates and measurements of FPGA memory enables appear in the [power study](POWER.md).
* **Sending what actually arrived.** V5 can complete the receive and send separately using a host. V6 copies the received byte to the serializer in one instruction. A deliberately incorrect initial host byte, varied incoming values and a negative test on V5 distinguish a real autonomous result from a scripted reply.
* **Restarting with arbitrary state.** A short loss of selection exposed a weakness when the design clock did not observe the inactive level. The release synchronizer now remembers that event and waits for qualified clocks before enabling the engine. We also send a complete image to a four-state gate netlist from unknown initial memory. This exposes cases a two-state FPGA run or logic equivalence proof can miss.

## Evidence by layer

| Layer | What the test observes | Remaining boundary |
|---|---|---|
| Assembler, link map and host | Program encodings, relocated windows, length limits, CRC, framed uploads and error handling | Upload CRC does not authenticate a host or protect subsequent payloads. |
| RTL and formal | Instruction retirement, GPIO drive/release, ownership, queues, reset, waits and fault paths. Independent peers check protocol behavior. | Formal claims have stated models, assumptions and bounds. See the [proof records](../formal/) and [protocol checks](evidence/protocol-checks.json). |
| Physical FPGA | Volatile configuration of an actual XC7Z010. A separate digital peer and recorder observe wire transitions and replies. | The peer is in the programmable logic. The external headers, real sensor, USB/Ethernet PHYs and ASIC pad delays are outside this test. |
| ASIC implementation | Routed IHP cells, one SRAM macro, extracted timing, post-route functional simulation and Tiny Tapeout precheck | The project has no manufactured silicon measurements. External pull-ups, cable capacitance and real-device interoperability require a bench. |

The [specification](SPEC.md) gives intended rates, roles and unsupported modes. The [results](RESULTS.md) distinguish tested revisions. The [decision record](DECISIONS.md) names owner choices. AI drafted the RTL, programs, tools, fixtures, properties and report, then ran and analyzed the automated tests. The owner supplied the hardware and chose autonomous V6 as the lead. Technical review and the final competition submission are separate decisions.
