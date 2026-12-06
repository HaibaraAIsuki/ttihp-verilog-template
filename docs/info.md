## How it works

PPE-1 is a programmable digital protocol engine. A host can upload 256 16-bit instruction words after power-up. One sequencer controls four pins, takes timed samples and exchanges bytes with the host. One SRAM image can contain several programs. The host selects where each program starts and ends. Instructions define the protocol and its timing.

The example clock is 50 MHz. UART, SPI, I²C, JTAG and a 1-Wire single-device ROM read have software examples. Each covers the roles and modes named in the project documentation. Two entries in each byte queue decouple the host from transfers in progress. V6 firmware can read an I²C register, release the bus, and send the returned value on a third pin as a UART frame without an intervening host command. New pin sequences can be assembled without changing this chip.

## How to test

Supply a continuous external clock and apply active-low reset for several rising edges after selection. Idle host CS_n high and SCLK low. Use ui[0] for CS_n, ui[1] for SCLK and ui[2] for serial input. While CS_n is low send four zero bits, a 4-bit command, and a 16-bit argument, MSB first. Set data before the rising serial edge. Allow at least four system clocks per half-period, data setup and CS transition. Raising CS_n commits the frame. Drive ui[4:3] to select a readback page and read uo[7:0] after it settles. Pages 0 through 3 expose the result, status, queue flags and oldest RX byte.

For a short pin test, send CLEAR (1, argument 0), then APPEND (2) for each of hexadecimal words 2111, 1FFF and 0000. CONFIG (3, argument 0) enables push-pull operation. START (5, argument 3) executes the image. Lane 0 drives high through a 4,096-clock wait and then releases. On status page 1 expect A2 hexadecimal. Repeat with CONFIG equal to one and the same high write releases the open-drain lane. Status A0 means idle, A1 running and A4 fault. Reset or power loss requires a fresh upload.

For everyday use, assemble the text examples with the supplied tool. The checked host driver seals the image with a CRC and can select a bounded program window before starting it. Software may request a stop at a program-defined boundary. PARK immediately releases the pins while retaining the image. A forced stop can truncate an external transaction. Use the program's STOP or idle sequence when a peer requires it.

## External hardware

The host uses dedicated inputs and outputs. Keep the four bidirectional protocol pins free for the external peer. UART uses TX and RX on lanes 0 and 1. SPI uses SCLK, MOSI, MISO and active-low select on lanes 0 through 3. I²C uses SCL and SDA on lanes 0 and 1 with external pull-ups and CONFIG mask 3. JTAG uses TCK, TMS, TDI and TDO on lanes 0 through 3. Single-drop 1-Wire uses lane 0 with a pull-up. In normal mode, lanes 4 through 7 are released. Match I/O levels and provide a common ground. Give released bus inputs their required idle bias. Analog timing and bus loading must be verified on the actual application board.

V7 stream-k adds an experimental digital link at a target clock of 50 MHz. Send command E with argument D6xx while idle and fault-free to select it. The low byte sets the prefix length excluded from CRC. When the running program drives logical lane 0 high, the host switches from serial control to synchronous bytes. UI carries TX data and UO carries provisional RX data. UIO bits 0 through 7 carry TX valid (in), last (in), ready (out), RX valid (out), digital TX (out), digital RX (in), RX complete (out) and error (out). Buffer received bytes externally until completion and check error before accepting them. Restore serial idle before issuing another command. The digital loopback test does not cover an analog PHY or cabling.
