# ACZ702 hardware verification

The FPGA runs the complete Tiny Tapeout top level and its writable program memory. It also contains test equipment that is excluded from the ASIC file list. A USER1 JTAG link gives the PC access to a host-frame transmitter, independent digital peripherals, and a timestamped event recorder. A USER2 link gives the PC an independent clock source for driving and sampling digital signals. One PL configuration supports repeated changes of the emulated protocol by loading PPE machine code.

The target is an ACZ702 V2.2 fitted with an XC7Z010CLG400-1. The normal image uses only the U18 50 MHz clock input as a user I/O pin. The USB debugger must enumerate as a single Digilent-compatible FT232H. The JTAG configuration is volatile. These scripts do not write flash, modify an operating-system setting, or configure the Arm processing system.

Open the [recorded board waveforms](evidence/waveforms.html) in a local browser. The [hardware report](REPORT.md), [campaign manifest](evidence/board-summary.json) and [epoch checksums](evidence/epochs.csv) give the measurements and their scope.

## Reproduce a test

For the current competition sources, `bash fpga/build.sh runs/my-board-build` picks up the canonical core, wrapper, input filter and portable FPGA memory. Select a new directory on every run. The commands below pin the V4d comparison instead.

Run from the project root. The openXC7 and OSS CAD Suite installations already present on this workstation are used by default. Override OPENXC7_ROOT and OSS_CAD_SUITE to select equivalent installations. Use a fresh output directory for each campaign. The build retains source snapshots, exact checksums, routed timing and a bitstream.

```sh
mkdir -p runs/board-reproduction
PPE_ENGINE=experiments/pad_release/ppe_engine.v PPE_TOP=experiments/v3/project.v \
  PPE_EXTRA_RTL=experiments/filter/ppe_sample_filter.v PPE_PORTABLE_RAM=1 \
  bash fpga/build.sh runs/board-reproduction > runs/board-reproduction/build.log 2>&1
python3 -B fpga/campaign.py --revision 4 --bit runs/board-reproduction/board.bit \
  --out runs/board-reproduction/tests --seed 0x4d01 --random 3 \
  --suites release_hold system spikes hostpins onewire tap_pause filter seal resident \
    asynchronous continuous fifo mixed targets i2c spi jtag uart pulse disturb margins recovery stop_rise jtag_margin tdo_aperture
python3 -B fpga/park.py --out runs/board-reproduction/parked.json
```

For the tested fixture, SHA-256 of the V4d core is `c8384834d3d53240f06e0ed2f93cfb80c4e1867cee728865edc16811ed7dbf0d` and the tested bitstream is `8dea8dc12a20e69b5d7f33105b1c9e0db4b18b45e5f31506da07d9d6fae56d9e`. Build tools can embed different metadata in a regenerated bitstream. Compare the saved RTL and constraints before interpreting results. The candidate preserves the one-read-edge interface of the IHP macro. The qualified V4d FPGA build uses sixteen RAM256X1S distributed RAM primitives with registered data. Its single RAMB36E1 belongs to the event recorder. FPGA timing covers the Zynq build only. It does not demonstrate IHP macro placement, analog behavior, ESD, bus loading or ASIC timing closure.

## What is measured

| Facility | Evidence |
| --- | --- |
| Buffered event recorder | Up to 512 entries at 20 ns granularity. Rows include time, protocol pin levels, test-partner and DUT drive signals, and status. It rejects unsigned timestamp wrap, overflow, clashing high/low drivers, unsafe output enables and incomplete expected transactions. |
| UART | Byte values in both directions, 9600 and 115200 baud, clock mismatch, false starts, invalid stop, stuck idle. Continuous firmware sends and receives back-to-back frames. Seeded FIFO tests cover underflow, backpressure, overrun, ordering and reset. |
| SPI | Four modes, both directions, shifted bits, chip select, exact 25-clock master half-cycles. An external USB oscillator also clocks the FPGA as a peripheral. |
| I²C | Clock and data driver enables, actual S/Sr/P, address, data, ACK/NACK, stretching and timeout. Target state machine models an addressed register read. Digital setup and hold checks use [NXP UM10204 Table 10](https://www.nxp.com/docs/en/user-guide/UM10204.pdf). |
| 1-Wire | A separate synthesized single-drop ROM device supplies an eight-byte DS18B20-style ROM, presence pulses, CRC errors and late responses. Test software drains the RX FIFO after deliberate backpressure. |
| Upload and input qualification | Single-bit corruption, checksum failure, disabled stale images, independently clocked pulses, and the 1–4-clock digital filter boundary. |
| JTAG | Independent 16-state target, reset convergence from all initial states, 1–8-bit IR/DR scans, last-bit handover and target data readback. |
| Reload and switch | Firmware-only pulse coding and ordered transitions between protocol families. The resident variant loads the 256-word image once and tests relocation, windows, bad jumps, faults, PARK, checkpoints and the last SRAM address. |
| Host serial access | USER1 can generate valid or malformed host frames. In hostpins the PC clocks the actual ASIC host interface via USER2 and reads actual output pages. |
| Fault interruption | A cycle timer asserts reset, deselects the chip, or transmits ABORT during each of the four protocols. The trace checks driver release and the next operation checks recovery. |

The four bidirectional lanes use an internal digital cable model. Released lines are assigned the configured pull value. A trace low/high sample is a digital threshold observation. It provides no measurement of output voltage, analog rise time or metastability lifetime. A separate build can sample two PCB I²C lines as **inputs only**. The passive build does not send an address or validate an external device.

Each campaign writes a JSON-lines file containing the input program and observed results. Extended suites also preserve raw USER2 bytes, queue outputs, or resident segment maps. The summary gives the random seed, script hashes and counts. A scenario can contain several protocol frames or checks. Counts describe completed scenario records. For sustained campaigns use `fpga/soak.py`. Between independent suites the test fixture resets, including its fault timer. Tests for back-to-back operation retain live state within their own suites. It freezes the Python input tree, varies seeds and test order, records a digest per epoch, and stops on the first failing epoch. Write `STOP_AFTER_EPOCH` in its output directory to stop cleanly. Final reset and deselection leave the DUT protocol lanes released.

## Clock domains and transport

USER1 is a 32-bit access register. USER2 outputs a four-bit driver mask and four-bit value on each completed eight-TCK symbol and captures the resulting pin levels and direction signals. It uses a separate USB-adapter oscillator. The DAP BYPASS register adds a serial-bit delay on the way to the PL. `async_link.py` accounts for this and for the two-symbol return latency. The lab adapter's actual symbol periods are calibrated from its measured transitions. A nominal FTDI divider value alone gave incorrect UART timing. The fabric event sample is registered before both change detection and RAM writes. This avoids losing an asynchronous edge when these consumers otherwise receive different samples.

For the instruction values and supported USER JTAG functions see the [AMD Zynq TRM](https://docs.amd.com/r/en-US/ug585-zynq-7000-SoC-TRM/AMD-TAP-Controller). The manufacturer identifies U18 as the 50 MHz clock, R14 as audio I²C data and T10 as clock in its [ACZ702 pin table](https://fpga.cn/forum.php?mod=viewthread&tid=29058). Its [HDMI example](https://corecourse.cn/forum.php?extra=&mod=viewthread&tid=29823) uses LVCMOS33 for this bus. Confirm variant, pull-ups and bus ownership before any separate physical transaction. Nothing in the normal image connects the emulated GPIO to those PCB pins.

## Audit the evidence

```sh
python3 -B fpga/check_evidence.py
python3 -B fpga/publish.py --runs runs/board-campaign --out runs/board-publication
```

The first command needs only the published waveform records. It decodes the observed traffic and also checks that deliberate changes to data, timing, drive behavior and release sequencing are detected. The second command needs the original lab run directories. It recomputes the hash of each completed long-run epoch, compares paired release traces and emits compact JSON and CSV. Keep failed runs with the matching successful rerun.

To rerun the portable C host against the PL currently loaded with this fixture, compile the host library on the workstation. The Python adapter only connects its callbacks to pins over USB and captures evidence. Use a fresh `--out` directory.

```sh
cc -std=c99 -O2 -Wall -Wextra -Werror -fPIC -shared tools/c/ppe1.c \
  -o runs/board-reproduction/libppe1.so
python3 -B fpga/c_host.py --library runs/board-reproduction/libppe1.so \
  --bit runs/board-reproduction/board.bit --out runs/board-reproduction/c-host --rounds 8
```

The C host test and public-pin test use the same board lock as the soak. A link reset and deselection are checked at the end of the C host session.

## Optional builds

The normal V4d build remains available. Set `PPE_ENGINE=experiments/sram_idle/ppe_engine.v` to test the V5 read suppression candidate, or `PPE_ENGINE=experiments/forward/ppe_engine.v` for the V6 byte-forward candidate. Use a separate output directory for each build.

- `PPE_LAB_DEVICES=1` adds an independently clocked read-only SPI NOR and a 32-bit IDCODE TAP. Run `--suites devices showcase` only on this extended fixture.
- `PPE_BLOCK_RAM=1` forces a single Xilinx block RAM for instruction storage. Confirm the `bench.dut.engine.memory.0.0` RAMB18E1 in the synthesized netlist. The trace recorder is separate.
- `PPE_MEMORY_COUNTERS=1` instruments a copied source snapshot with three output-only observation wires and counters. Use this with `PPE_BLOCK_RAM=1` and compare `--suites memory_old` on V4d with `--suites memory_new` on V5. `probe-manifest.json` records hashes before and after instrumentation. Neither the source PPE module nor its competition top is modified in place.
- `--suites forward_old` on V5 and `--suites forward_new` on V6 compare the same autonomous echo and I²C-to-UART programs.

Unlike the shell’s current directory, the `runs/board-campaign` files may be too large to keep in the repository. The published records contain their hashes and compact results. To freeze the build command while running other edits, invoke `bash -c "$(cat fpga/build.sh)" fpga/build.sh OUTPUT` with the same build environment.
