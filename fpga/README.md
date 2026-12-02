# ACZ702 hardware verification

The FPGA runs the complete Tiny Tapeout top level and its writable program memory. It also contains test equipment that is excluded from the ASIC file list. A USER1 JTAG link gives the PC access to a host-frame transmitter, independent digital peripherals, and a timestamped event recorder. A USER2 link gives the PC an independent clock source for driving and sampling digital signals. One PL configuration supports repeated changes of the emulated protocol by loading PPE machine code.

The target is an ACZ702 V2.2 fitted with an XC7Z010CLG400-1. The normal image uses only the U18 50 MHz clock input as a user I/O pin. The USB debugger must enumerate as a single Digilent-compatible FT232H. The JTAG configuration is volatile. These scripts do not write flash, modify an operating-system setting, or configure the Arm processing system.

## Reproduce a test

Run from the project root. The openXC7 and OSS CAD Suite installations already present on this workstation are used by default. Override OPENXC7_ROOT and OSS_CAD_SUITE to select equivalent installations. Use a fresh output directory for each campaign. The build retains source snapshots, exact checksums, routed timing and a bitstream.

```sh
mkdir -p runs/board-reproduction
PPE_ENGINE=experiments/sram_b/ppe_engine.v PPE_TOP=experiments/v3/project.v \
  PPE_PORTABLE_RAM=1 bash fpga/build.sh runs/board-reproduction \
  > runs/board-reproduction/build.log 2>&1
python3 -B fpga/campaign.py --revision 4 --bit runs/board-reproduction/board.bit \
  --out runs/board-reproduction/tests --seed 0x4b01 --random 4 \
  --suites resident hostpins asynchronous continuous fifo mixed targets i2c spi jtag uart pulse disturb
```

The SRAM candidate uses synchronous FPGA memory with the same one-read-edge interface as the IHP macro model. FPGA timing covers the Zynq build only. It does not demonstrate IHP macro placement, analog behavior, ESD, bus loading or ASIC timing closure.

## What is measured

| Facility | Evidence |
| --- | --- |
| Buffered event recorder | Up to 512 entries at 20 ns granularity. Rows include time, protocol pin levels, test-partner and DUT drive signals, and status. It rejects unsigned timestamp wrap, overflow, clashing high/low drivers, unsafe output enables and incomplete expected transactions. |
| UART | Byte values in both directions, 9600 and 115200 baud, clock mismatch, false starts, invalid stop, stuck idle. Continuous firmware sends and receives back-to-back frames. Seeded FIFO tests cover underflow, backpressure, overrun, ordering and reset. |
| SPI | Four modes, both directions, shifted bits, chip select, exact 25-clock master half-cycles. An external USB oscillator also clocks the FPGA as a peripheral. |
| I²C | Clock and data driver enables, actual S/Sr/P, address, data, ACK/NACK, stretching and timeout. Target state machine models an addressed register read. Digital setup and hold checks use [NXP UM10204 Table 10](https://www.nxp.com/docs/en/user-guide/UM10204.pdf). |
| JTAG | Independent 16-state target, reset convergence from all initial states, 1–8-bit IR/DR scans, last-bit handover and target data readback. |
| Reload and switch | Firmware-only pulse coding and ordered transitions between protocol families. The resident variant loads the 256-word image once and tests relocation, windows, bad jumps, faults, PARK, checkpoints and the last SRAM address. |
| Host serial access | USER1 can generate valid or malformed host frames. In hostpins the PC clocks the actual ASIC host interface via USER2 and reads actual output pages. |
| Fault interruption | A cycle timer asserts reset, deselects the chip, or transmits ABORT during each of the four protocols. The trace checks driver release and the next operation checks recovery. |

The four bidirectional lanes use an internal digital cable model. Released lines are assigned the configured pull value. A trace low/high sample is a digital threshold observation. It provides no measurement of output voltage, analog rise time or metastability lifetime. A separate build can sample two PCB I²C lines as **inputs only**. The passive build does not send an address or validate an external device.

Each campaign writes a JSON-lines file containing the input program and observed results. Extended suites also preserve raw USER2 bytes, queue outputs, or resident segment maps. The summary gives the random seed, script hashes and counts. A scenario can contain several protocol frames or checks. Counts describe completed scenario records. For sustained campaigns use `fpga/soak.py`. It freezes the Python input tree, varies seeds and test order, records a digest per epoch, and stops on the first failing epoch. Write `STOP_AFTER_EPOCH` in its output directory to stop cleanly. Final reset and deselection leave the DUT protocol lanes released.

## Clock domains and transport

USER1 is a 32-bit access register. USER2 outputs a four-bit driver mask and four-bit value on each completed eight-TCK symbol and captures the resulting pin levels and direction signals. It uses a separate USB-adapter oscillator. The DAP BYPASS register adds a serial-bit delay on the way to the PL. `async_link.py` accounts for this and for the two-symbol return latency. The lab adapter's actual symbol periods are calibrated from its measured transitions. A nominal FTDI divider value alone gave incorrect UART timing. The fabric event sample is registered before both change detection and RAM writes. This avoids losing an asynchronous edge when these consumers otherwise receive different samples.

For the instruction values and supported USER JTAG functions see the [AMD Zynq TRM](https://docs.amd.com/r/en-US/ug585-zynq-7000-SoC-TRM/AMD-TAP-Controller). The manufacturer identifies U18 as the 50 MHz clock, R14 as audio I²C data and T10 as clock in its [ACZ702 pin table](https://fpga.cn/forum.php?mod=viewthread&tid=29058). Its [HDMI example](https://corecourse.cn/forum.php?extra=&mod=viewthread&tid=29823) uses LVCMOS33 for this bus. Confirm variant, pull-ups and bus ownership before any separate physical transaction. Nothing in the normal image connects the emulated GPIO to those PCB pins.
