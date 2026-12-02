# Writing and loading a new protocol

1. Write a text file with instructions and labels. Use [the examples](../programs/) as starting points.
2. Run `python3 tools/assembler.py programs/spi.ppe -o spi.hex`. The basic assembler targets the 64-word v3-compatible profile, including BRPIN, FAIL, TXGET and RXPUT. For a v4 resident image with 256 addressable words, relocated branches and CHECKPOINT instructions, use `python3 -m tools.resident inputs... --hex resident.hex --map resident.json`. Add `--isa v1` or `--isa v2` to reject instructions unsupported by an archived engine. Each output line is one 16-bit word in program order. Binary output uses little-endian words. The wire loader sends each decoded word most-significant bit first.
3. Give the Python [host driver](host.py) three board functions. `write_ui(byte)` updates the digital inputs simultaneously. `read_uo()` returns the dedicated outputs. `wait_half()` waits at least four active system clocks. A slow adapter is fine when loading an image. Keep the system clock running at the program's designed rate during the transaction.
4. Select the design, run its external clock and apply reset. Leave the host chip select high and serial clock low before using the driver. For the 1 MHz SPI controller example, connect a suitable independently powered peripheral with compatible levels and common ground. The host driver itself only uses the dedicated input and output buses.

```python
from tools.host import CheckedHost, read_hex
host = CheckedHost(write_ui, read_uo, wait_half)
host.load(read_hex("spi.hex"))
host.start(0x93)
received = host.finish(1000)
```

The number of polls is an application limit. A timeout issues ABORT and raises an error; load again before retrying. An application can load several programs from the host filesystem, one at a time. Keep an idle pull-up on released chip select. Always set the two-bit open-drain mask when loading the I²C program. Register-pin indices and supply voltages depend on the board. The Zynq lab fixture supplies its own virtual peer and serial host. Its JTAG bridge is separate from the chip's programmable JTAG example.

The legacy 64-word driver checks only the number of received frames. The current checked driver also verifies a CRC-16 over the image. Neither method authenticates the program. Programs run without memory protection from the host. Use a trusted local source and exercise a known pin trace after loading. Refresh the image after power loss or sustained deselection.

## Resident programs and upload verification

Use `python3 -m tools.resident INPUT... --hex image.hex --map windows.json` on a computer. Each program is assembled in its own namespace. Absolute branch operands are interpreted as offsets in the individual program and relocated. The tool rejects branches outside their own program and totals above 256 words. The resulting map gives each program's inclusive bounds. The smaller assembler accepts the 64-word compatibility profile.

Use `CheckedHost` for the 256-word CRC-capable core. A [C99 microcontroller implementation](c/README.md) accepts the same three callbacks. `load(words)` downloads and seals the full image. `select(first,last,open_drain,qualify)` flushes old state, selects a window and sets the pin modes. Use `start(payload)`, `finish(polls)`, and `push(byte)` / `pop()` for streamed bytes. Empty pop returns None; received zero is a valid byte. A stop request acts at a program CHECKPOINT. Use PARK if a noncooperative program or faulty peer prevents a clean exit. Reapply the window and pin modes when changing roles.

## Offline workbench

Use [the nine-word sensor tutorial](../programs/workbench/README.md) to assemble an image, supply finite digital input events and inspect a VCD without an FPGA or a Verilog compiler. The runner reuses the same cycle model that the RTL differential tests use. It can report the difference between a program fault, a host-side observation deadline and a physically conflicting pair of digital drivers.
