# Protocol images

The candidate executes one loaded program at a time. Start with a 50 MHz engine clock. Choose the open-drain mask and host data byte before START. At END all GPIO drivers release and the host can read the result. Shared wires need defined idle levels after a transfer. See [the host driver](../tools/README.md) and [ISA](../docs/ISA.md).

| Source and role | GPIO lanes in order from 0 | Transaction | Inputs and result |
| --- | --- | --- | --- |
| [UART transmit](uart_tx.ppe) | TX | One 8N1 frame, LSB first | Host DATA is the byte. Add an idle-high bias if the line must remain high between runs. |
| [UART receive](uart_rx.ppe) | unused, RX | One 8N1 frame | Arm shortly before the falling start edge. A valid stop bit returns the byte. A bad start, bad stop or missing start within 512 observations faults. |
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

Baud choices are 9600 and 115200. Data and stop sample positions are derived from the rounded engine-clock period of a UART bit. The sample program uses one decision per bit. It checks the middle of the start and stop bits. The v1 image faults on a false start. The v2 image can discard it and search again.

I²C supports a single controller, 7-bit ordinary addressing, one payload byte and bounded clock stretching. The active target must hold SDA stable for the high phase and comply with setup and hold timing. Media rise time, voltage, bus capacitance, spike filtering, multi-controller arbitration, ten-bit addresses and bus recovery are outside these demonstrations. An unresponsive target may leave a wire physically low even after the controller releases it. v1 signals a NACK by releasing the pins and setting fault. [The v2 examples](../experiments/v2/programs/) emit STOP first when SCL can rise.

JTAG scan widths can be varied from 1–8 DR bits. An IR width of 2–8 is appropriate for standard TAPs. The generator also accepts one IR bit as a synthetic boundary test. Narrow DR responses occupy the upper bits of the result because of the LSB-first shift convention. The example handles one short scan chain. It does not implement IDCODE discovery, debug access or FPGA configuration.

In the custom protocol, every symbol starts by raising the input and ends by pulling it low before the next slot. Widths on opposite sides of the 16-clock classification threshold give different bits. The sample program does not reject every malformed width. Too-short low gaps can merge symbols and a missing transition can time out. See [the executable tests](../verification/README.md) for checked margins.
