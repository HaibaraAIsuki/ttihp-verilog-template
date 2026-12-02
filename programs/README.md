# Protocol images

These example images use the v3-compatible ISA on a common sequencer. The 64-word v3 engine accepts one image at a time. The 256-word v4 resident candidate can hold several programs and selects one bounded address range to execute. It still executes one program at a time. Start with a 50 MHz engine clock. Choose the open-drain mask and host data byte before START. At END all GPIO drivers release and the host can read the result. Shared wires need defined idle levels after a transfer. See [the host driver](../tools/README.md) and [ISA](../docs/ISA.md).

| Source and role | GPIO lanes in order from 0 | Transaction | Inputs and result |
| --- | --- | --- | --- |
| [UART transmit](uart_tx.ppe) | TX | One 8N1 frame, LSB first | Host DATA is the byte. Add an idle-high bias if the line must remain high between runs. |
| [UART receive](uart_rx.ppe) | unused, RX | One 8N1 frame | Arm shortly before the falling start edge. A valid stop bit returns the byte. A bad start, bad stop or missing start within 512 observations faults. |
| [Continuous UART RX](uart_rx_stream.ppe) and [TX](uart_tx_stream.ppe) | RX on lane 1 or TX on lane 0 | Consecutive 115200-baud 8N1 frames | RXPUT appends each received byte and faults if the two-byte queue is full. TXGET waits for each outgoing byte. Keep the host service rate high enough for continuous operation. |
| [SPI controller](spi.ppe) | SCK, MOSI, MISO, CS active low | One MSB-first byte with full-duplex return, 1 MHz | Host DATA goes to MOSI. Result is MISO. Select mode 0–3 in the generator. Bias CS high when released. |
| [I²C controller write](i2c_write.ppe) | SCL, SDA | START, address+write, host byte, STOP | Use open-drain mask 3 and a pull-up on each line. Each byte needs a receiver ACK. |
| [I²C controller register read](i2c_read.ppe) | SCL, SDA | START, address+write, register byte, repeated START, address+read, data, final NACK, STOP | DATA is a register selector. The result is one read byte. The example does not assume any particular sensor. |
| [JTAG controller](jtag.ppe) | TCK, TMS, TDI, TDO | Five TMS-high clocks, IR scan, DR scan, Run-Test/Idle | DATA shifts onto TDI in the DR phase. The result is captured DR data, LSB first. The example never accesses the development board's own configuration TAP. |
| [Custom pulse-width receiver](pulse_rx.ppe) | input | Eight 32-clock symbols with nominal high widths 8 and 24 | Sample 16 clocks after the synchronized high level is observed. Decode LSB first. This example uses the same hardware as the four standard families. |

The examples run as digital logic. The hardware programmer and GPIO connector on a particular board are separate from these logical assignments. Verify the board's pin mapping, voltage domain, driver ownership and biasing before connecting a physical peer.

## Generate a different image

The checked-in source files use 115200 baud, SPI mode 0, I²C address 0x52 at the 400 kHz class, or four IR and eight DR bits as applicable. Each text file assembles with the following command.

```sh
python3 -m tools.assembler programs/spi.ppe -o spi.hex
```

Use [the generators](../tools/programs.py) to vary supported rates and modes, or edit the assembly directly.

```python
from tools.programs import uart_rx_source, uart_tx_source, spi_source, i2c_source, jtag_source
from tools.assembler import assemble

uart = assemble(uart_rx_source(9600))
mode3 = assemble(spi_source(3))
read_sensor = assemble(i2c_source(read=True, address=0x48, khz=100))
scan = assemble(jtag_source(nbits=5, ir=3, ir_bits=4))
```

Baud choices are 9600 and 115200. Data and stop sample positions are derived from the rounded engine-clock period of a UART bit. The sample program uses one decision per bit. It checks the middle of the start and stop bits. The v1 image faults on a false start. The [re-arming image](uart_rx_rearm.ppe) and continuous receiver can discard it and search again.

I²C supports a single controller, 7-bit ordinary addressing, one payload byte and bounded clock stretching. The active target must hold SDA stable for the high phase and comply with setup and hold timing. Media rise time, voltage, bus capacitance, spike filtering, multi-controller arbitration, ten-bit addresses and bus recovery are outside these demonstrations. An unresponsive target may leave a wire physically low even after the controller releases it. The canonical write and read images emit STOP before setting fault on a NACK when SCL can rise. The legacy v1 generators release immediately on a NACK. See [the peripheral-role examples](../experiments/v2/programs/) for a one-byte I²C target and SPI peripheral.

JTAG scan widths can be varied from 1–8 DR bits. An IR width of 2–8 is appropriate for standard TAPs. The generator also accepts one IR bit as a synthetic boundary test. Narrow DR responses occupy the upper bits of the result because of the LSB-first shift convention. The example handles one short scan chain. It does not implement IDCODE discovery, debug access or FPGA configuration.

In the custom protocol, every symbol starts by raising the input and ends by pulling it low before the next slot. Widths on opposite sides of the 16-clock classification threshold give different bits. The sample program does not reject every malformed width. Too-short low gaps can merge symbols and a missing transition can time out. See [the executable tests](../verification/README.md) for checked margins.

## New protocols and longer transfers in revision 3

[1-Wire Read ROM](onewire_read_rom.ppe) was written after the original four protocol families. The unchanged revision 3 sequencer communicates with a digital model of **one externally powered DS18B20** using only lane 0 and a 48-word program. It issues reset, checks presence, sends command 0x33 LSB first, collects 64 bits into eight RX FIFO bytes and returns DQ to its idle released state. If the host falls behind, the program holds DQ released between complete bytes. The [host helper](../tools/onewire.py) checks the family byte and Dallas/Maxim CRC-8 before returning an identifier.

```python
from tools.onewire import read_rom
rom = read_rom(host, polls=120000)
print(rom.hex())
```

Use a 50 MHz system clock, open-drain mask 1 and a suitable external pull-up. The source of the timing windows, single-device restriction, family code and CRC rule is the [Analog Devices DS18B20 data sheet](https://www.analog.com/media/en/technical-documentation/data-sheets/ds18b20.pdf), especially “AC Electrical Characteristics”, “64-Bit Lasered ROM Code”, “CRC Generation” and “1-Wire Signaling”. This example does not perform a temperature conversion or implement multidrop ROM search, parasite power, a strong pull-up or overdrive. A real sensor or cable requires independent electrical validation.

[32-bit JTAG IDCODE](jtag_idcode.ppe) expects a single TAP whose reset-selected data register is IDCODE. It needs no device-specific programming sequence. It returns four little-endian FIFO bytes, shifts zero on TDI and exits to Run-Test/Idle. Use [read_idcode(host, polls)](../tools/jtag_idcode.py). Its checks reject a low mandatory bit zero and an all-ones response such as a floating pulled-high TDO. A plausible response alone does not authenticate or identify the intended device. The example does not enumerate a chain. For physical use, ensure a defined low TCK after release. See [AMD's IDCODE register description](https://docs.amd.com/r/en-US/ug570-ultrascale-configuration/Device-Identification-IDCODE-Register).

SPI controller firmware releases CS and SCK while keeping their inactive values stable before END zeros the internal output register. UART TX releases the driver with the stop level still high. An abrupt host abort or reset can truncate any active transaction.

## I²C bus recovery

[Bus clear](i2c_bus_clear.ppe) follows [NXP UM10204 §3.1.16](https://www.nxp.com/docs/en/user-guide/UM10204.pdf). Use only on an exclusively owned bus. Load the 25-word [generator](../tools/i2c_recovery.py) with SCL on lane 0, SDA on lane 1, and open-drain mask 3. Either 100 or 400 kHz can be selected for a 50 MHz engine. The host must allow the bus inputs to settle before START. No data byte is required.

With both lines initially high, the program waits for bus-free time and returns success without driving a pin. If SCL is high and SDA low, it pulses SCL up to nine times with SDA released. When SDA is observed high, it pulls SCL low, prepares SDA low, releases SCL and waits for it to rise. It then releases SDA, waits for the measured high level and allows bus-free time before ending. The rising SCL edge during STOP preparation is separate from the nine recovery pulses. On the ninth high interval there is one final 512-observation opportunity for SDA to recover before failure. The bus is fully released on every terminal path. DONE has result zero; a timeout or failed final high-level check produces FAULT. An external clamp can prevent a valid STOP. Hardware reset or a power cycle of a stuck target needs hardware outside this image. A second active controller could interpret recovery pulses as traffic.

## JTAG return-data timing option

[The 49-word scan](jtag_margin_scan.ppe) implements the same IR and DR operations as the 44-word canonical scanner. It gives a read bit its own TCK routine so that the synchronized SAMPLE observes the incoming TDO close to the next rising edge. At a 50 MHz clock, the ideal digital bypass requirement measured for these images fell from 5 ticks to 1 (100 ns to 20 ns). With four-sample filtering it fell from 8 ticks to 4 (160 ns to 80 ns). The new result does not require a post-rising hold on TDO in this digital fixture. Required external margin must still include I/O delays and clock uncertainty. Both filter modes use the same machine words. The sample and delay placement cost five additional program words and do not change the silicon.

## Seven resident programs

The [ready-to-load image](showcase/showcase.hex) and [window map](showcase/windows.json) place seven programs in 253 of the 256 words. One host upload suffices for UART RX, SPI mode 3, an I²C register read, JTAG scan, I²C bus clear, 1-Wire READ ROM and 32-bit JTAG IDCODE. The order makes it easy to reproduce the exact multi-protocol verification trace. Each window's open-drain mask is part of its programming contract. The host loads the hexadecimal words as 16-bit values and seals them against CRC BEDB. An independent test can regenerate and check both files.

```sh
python3 -B -m tools.showcase --verify programs/showcase
```

## Shorter SPI clock periods and a real command sequence

[The configurable byte program](../tools/spi_burst.py) supports modes 0–3. At 50 MHz, half-periods of 25, 10, 5 and 3 clocks correspond to 1, 2.5, 5 and 8.33 MHz inside an active transfer. A two-clock half-period makes a 12.5 MHz burst by unrolling the byte. It uses 42 program words versus 18 for the five-clock compact program. The external device must deliver data on time. A separately clocked USB host does not sustain these byte rates through its control port.

[The read-only serial NOR example](spi_nor_id.ppe) holds CS low across an entire 0x9F identification command and three response bytes. The program places the first two response bytes in the FIFO and the third in the result register. It requires empty queues at START and does not write, erase, or configure a device. See [Winbond's Read JEDEC ID description](https://www.winbond.com/upload/technical-support/f0f72951-b845-42ea-9010-faaeab26872f.pdf#page=47). The target used here is an FPGA logic model. The board's actual configuration flash was never contacted. At the 12.5 MHz profile, adding a single 20 ns return delay made the nonconstant NOR identification cases fail. Select a lower clock for a slower device and validate board-level timing.

## V6 autonomous services

| Source | Inputs and outputs | Host intervention |
|---|---|---|
| [UART echo](uart_echo.ppe) | 8N1 input on lane 1, reply on lane 0 | One START per request. A missing start, invalid start midpoint or bad stop faults. |
| [I²C sensor report](sensor_uart.ppe) | Repeated-START register read at 400 kHz on lanes 0–1, then a 115,200-baud frame on lane 2 | Stage a register and issue START. No host intervention between the two protocols. |
| [Persistent UART echo](uart_service.ppe) | 8N1 at 115,200 baud. Separate RX and TX lanes, request followed by response. | One START arms the service. Wait for the reply and turnaround before sending the next request. False starts and invalid stop levels yield no reply. REQUEST asks the program to finish at a checkpoint. |

Use `python3 -m tools.resident` to build these files. They require V6 for TXFROMRX. Only the host and selected program decide pin roles.
