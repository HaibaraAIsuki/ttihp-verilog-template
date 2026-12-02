# Writing and loading a new protocol

1. Write a text file with instructions and labels. Use [the examples](../programs/) as starting points.
2. Run `python3 tools/assembler.py programs/spi.ppe -o spi.hex`. Each line is one 16-bit word in program order. Binary output uses little-endian words. The wire loader sends each decoded word most-significant bit first.
3. Give the Python [host driver](host.py) three board functions. `write_ui(byte)` updates the digital inputs simultaneously. `read_uo()` returns the dedicated outputs. `wait_half()` waits at least four active system clocks. A slow adapter is fine when loading an image. Keep the system clock running at the program's designed rate during the transaction.
4. Select the design, run its external clock and apply reset. Leave the host chip select high and serial clock low before using the driver. For the 1 MHz SPI controller example, connect a suitable independently powered peripheral with compatible levels and common ground. The host driver itself only uses the dedicated input and output buses.

```python
from host import Host, read_hex
host = Host(write_ui, read_uo, wait_half)
host.load(read_hex("spi.hex"))
host.start(0x93)
received = host.finish(1000)
```

The number of polls is an application limit. A timeout issues ABORT and raises an error; load again before retrying. An application can load several programs from the host filesystem, one at a time. Keep an idle pull-up on released chip select. Always set the two-bit open-drain mask when loading the I²C program. Register-pin indices and supply voltages depend on the board. The Zynq lab fixture supplies its own virtual peer and serial host. Its JTAG bridge is separate from the chip's programmable JTAG example.

The four-bit host opcode, count checks and public status do not authenticate or checksum an upload. A correct frame count alone cannot detect a flipped payload bit. Programs run without memory protection from the host. Use a trusted local source and exercise a known pin trace after loading. Refresh the image after power loss or sustained deselection.
