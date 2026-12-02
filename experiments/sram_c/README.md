# Protected program images and selectable input filters

This revision combines a 256 × 16 single-port synchronous memory, bounded resident programs, queues, cooperative stops, an optional image checksum and per-lane input qualification. The same RTL can use a portable memory with registered output for FPGA tests. ASIC synthesis instantiates the IHP macro.

The host may seal an image by sending command 13 with CRC-16/CCITT-FALSE of the assembled words. The initial value is FFFF hexadecimal, polynomial 1021 hexadecimal, no final XOR, no reflection, high byte first. A matching nonempty image becomes read-only until CLEAR/reset. Read page 2 bit 7 for the seal status. A mismatch invalidates the full image and requires reloading. An unsealed image can still run through the earlier host ABI. The checksum detects accidental transfer errors; it provides no authenticity and does not protect runtime payloads.

CONFIG uses bits [3:0] for open-drain and [7:4] to enable four-sample qualification per input. With a lane enabled, four consecutive matching synchronized samples are needed to switch the observed level. This adds three clocks to a clean edge. Leave disabled for timing-critical inputs until the peer is checked. Reset, CLEAR, PARK and window selection clear filter state and disable the option.
