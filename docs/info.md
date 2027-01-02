## How it works

Four sealed engines can start on one common trigger. All four accept ordinary programs. Each engine independently supports B601, an optional sampled-level guard and table lookup profile. It partitions each participating engine's existing 256-word SRAM into 128 instruction words and 128 table words. Each engine publishes its own 16-bit sample. All four engines can read any slot and track updates independently.

A PicoRV32 controller loads four programmable timing engines. The program can park the pins and hand them to a streaming engine or a digital RMII datapath. Six single-port SRAMs hold controller code, data and engine programs. Input, output and bidirectional banks each have eight pins. Check the firmware route table before connecting any external device.

## How to test

Run the commands in README.md. With the design selected, release reset and drive zero for four clocks. At each rising edge send one UI byte. Supply a 4096-byte little-endian image in 32-bit words, most significant nibble of each word first. Use 0x8n for each of 8192 data nibbles, followed by four 0x9n nibbles of CRC-16/CCITT-FALSE in descending order over the transmitted bytes. UO 0x51 indicates acceptance. Use 0x40 to start. Before execution 0x20 restarts loading. During execution it is ordinary input. After reset or deselection reload the whole image.

Run `make -C test` with the project test dependencies. The V10 tests exercise four independent B601 selections, a rejected command, a misaligned processor store and concurrent SPI targets. Reset or CLEAR restores the base profile. Firmware must align word and halfword accesses. A CPU trap requires reset and reload.

## External hardware

The example uses a synchronous external host and an independent digital RMII peer at a 50 MHz reference clock. A physical link requires an external PHY, compatible electrical levels and timing verification. Firmware selects the mode and configures the routes. The host supplies frame bodies and drains the receive stream. V9.3 framed receive accepts eight through fifteen 0x5 nibbles followed by 0xD. The host must locate that delimiter in the received nibbles before packing body bytes. The datapath handles padding and FCS. The SPI board measurements use FPGA prototypes. The RMII tests use digital peers. Confirm I/O voltage, output-disable delay and external timing on the target board.

AI assisted with RTL, firmware, formal properties, physical optimization, FPGA testing and documentation. Human release review is pending.
