# Independent protocol verification

The peer tests compile the Verilog engine with Verilator and drive only its public clock, command and pin ports. The peer receives the resolves of the DUT's output values and enables, together with the peer's own line levels. Expected transactions come from wire-level models. They do not read the DUT program counter, instruction, shift register or timer. The serial host, timing constraints, real FPGA and physical signoff have separate verification records.

From the repository root, run the standard-library assembler tests, build the engine and run both pin-level suites.

```sh
python3 -B -m unittest -v verification.test_assembler
bash verification/build_engine.sh runs/verification/v3 experiments/v3/ppe_engine.v
python3 -B -m verification.protocols --library runs/verification/v3/engine.so --rounds 256
python3 -B -m verification.candidate_protocols --library runs/verification/v3/engine.so --rounds 256
```

The first protocol command passed **4,148** transactions with seed 1347437873. The second passed **2,652** with seed 13283813. The tested v3 engine SHA-256 was `090e7592b6a0db9942403bb0d6ed5f1fb1b9a6e747bd9d8e65e0b76c78fc0bec`. Tools were Verilator 5.020, Python 3.12.3 and the host C++ compiler. Temporary binaries live under `runs/verification/`. Rebuild after changing the RTL.

To reproduce the legacy v1 core, build `experiments/v1/ppe_engine.v` into a different directory and supply its library with `--legacy-i2c` to the first suite. v1 produced the same 4,148 count with the legacy NACK outcome. To test the intermediate v2 core, build `experiments/v2/ppe_engine.v` and run the two current suites. Continuous streaming needs v3 and separate host-port tests.

## What the peers check

| Workload | Peer and evidence | Limits |
| --- | --- | --- |
| UART TX and RX | Decode start, eight data bits and stop. For v1-compatible images, run all 256 byte values at 9600 and 115200 baud per direction. The RX sender alternates between nominal, −2% and +2% bit periods, with a fractional initial phase rounded at each independent edge. Test idle timeout, short start and bad stop. For re-arming RX, insert up to four false starts before real frames. | Directed bit errors outside sampling windows can go undetected. The single-byte images need a host START for each frame. |
| SPI controller | A remote responder prepares MISO data independently and samples MOSI on the specified CPOL/CPHA edge. Check each of the 16 SCK edges, CS ordering, all four modes and both bytes. Delay target MISO launch by 0–23 clocks across the cases. | 1 MHz SCK at a 50 MHz engine clock. Circuit propagation and wiring are unmodelled. |
| SPI peripheral | External controller issues all four modes with 25–35 clocks per half-cycle. Verify every returned and received byte, CS before/after the transfer, early CS at 15 edge positions and a frozen SCK recovered using ABORT. | Worst observed MISO setup at the peer was 19 engine clocks. Worst observed release after early CS in 60 tests was 5 clocks. These are sample observations. |
| I²C controller | An open-drain target decodes physical START, repeated START, 7-bit address, read/write bit, data, all acknowledge slots and STOP. Each of the 256 data patterns is exercised for each of two transaction types and two speed classes. Check SDA/SCL stuck low, every master-transmitted NACK position, and finite stretching around its last-success edge. | One byte per transaction. At a 20 ns clock, a released SCL held low 509 additional clocks passed and 510 faulted with the default sampling path. No promise of unlimited clock stretching. |
| I²C target | An independent external controller first sends a transaction with a nonmatching address/direction and expects no ACK. It then reads or writes the matching address once. Check SDA release, ACK, final NACK, STOP, malformed extra clocks and invalid ACK after the transmitted read byte. | At 100 and 400 kHz, with positive half-period jitter of up to 15 engine clocks. Target does not stretch SCL. Monitor checks digital levels. |
| JTAG controller | Independent 16-state TAP model captures IR/DR, exposes TDO on falling edges, samples TDI on rising shift edges and updates on falling Update edges. Begin from random states, force reset by TMS and compare loaded IR, resulting DR, rising-edge count and final idle state. Test DR widths 1–8 with IR widths 1, 4 and 8. | The one-bit IR case is synthetic. TDO can be delayed by up to 19 clocks in this regression. The target model and scans run entirely inside the test fixture. |
| Pulse-width receiver | Independent sender supplies eight symbols with varied widths of 6–10 clocks for zero and 22–26 for one. All 256 bytes decode. | An example classification rule. It does not detect every malformed width or overlapping symbol. |

The I²C monitor checks low/high times, data setup, repeated START setup, START hold, STOP setup, bus-free time and minimum clock period. Parameters follow Table 11 in [NXP UM10204 Rev. 7](https://www.nxp.com/docs/en/user-guide/UM10204.pdf). A nominal 50 MHz engine gives 20 ns per clock. The simulated corrected register-read image measured these minimum values in engine clocks.

| Class | SCL low | SCL high | Data setup | Repeated START setup | START hold | STOP setup | SCL period |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 100 kHz | 242 | 258 | 241 | 258 | 255 | 258 | 500 |
| 400 kHz | 71 | 54 | 70 | 54 | 51 | 54 | 125 |

These figures are from ideal digital pads with the original direct finish path. The revised STOP cleanup and actual external delays may lengthen individual intervals. Monitor assertions check the floors on every successful transaction in the current suite. For JTAG register-edge behavior, see [Texas Instruments SN74LVT8986](https://www.ti.com/lit/ds/symlink/sn74lvt8986.pdf).

## Failures that changed the result

1. The first I²C programs ran slightly fast even though their low and high delays individually met the respective minima. The shortest read periods were 498 and 123 clocks at the two speed classes. The independent FPGA waveform also showed 499 and 124 clocks on writes. Increasing the low delay by two clocks repaired the rate ceiling. The monitor now checks full periods.
2. On some read data, the first emulator of the I²C peripheral itself drove SDA again after the final NACK. If the next hypothetical byte had MSB zero, it masked the STOP. Fixing the test target's final-NACK state made all 256 patterns meaningful.
3. An actual v1 NACK terminated execution while SCL and SDA were already high. Releasing those drivers could not create the low-to-high SDA transition of a STOP. The v2/v3 firmware now finishes the ACK pulse and issues a STOP before reporting failure. An SCL physically held low can still prevent STOP.
4. For a known alternating-bit example, delaying SPI MISO or JTAG TDO by 24 clocks produced an incorrect byte while the transaction completed. At 23 clocks the same fixture returned the expected byte. This illustrates the launch-to-sample budget and provides no signal-integrity measurement.

[Optional input-filter work](../experiments/filter/README.md) has separate asynchronous-phase, formal and injected-noise results. No simulator can prove pad thresholds, metastability recovery probability, impedance, PCB signal integrity or final ASIC timing.

## 1-Wire identification and 32-bit JTAG

```sh
bash verification/build_engine.sh runs/verification/v3 experiments/v3/ppe_engine.v
python3 -B -m verification.onewire_peer --library runs/verification/v3/engine.so --rounds 256
bash verification/build_top.sh runs/verification/top experiments/v3/ppe_engine.v experiments/v3/project.v
python3 -B -m verification.onewire_host --library runs/verification/top/top.so
python3 -B -m verification.jtag_idcode --library runs/verification/top/top.so --rounds 64
```

The 1-Wire pin peer passed 256 ROM trials (seed 1923872). It generated an independent CRC by forward polynomial division of bit-reversed input bytes. The host independently used a reflected shift and XOR. It accepted all 204 valid ROMs and rejected all 52 deliberately damaged CRCs. Twenty-four of the 256 trials delayed host service by 2 ms and observed a long released-high inter-byte gap. Missing presence, a bus stuck before reset, an unreleased presence and a mid-read stuck line each faulted. The peer decoded the 0x33 command on all successful transfers.

With the 50 MHz clock, the peer measured 491.68 µs reset low and 514.24 µs reset recovery before command transmission. Command write-low widths were 6 µs or 63 µs, read initiation was 2 µs and consecutive within-byte read slots were 69.98 µs apart. On a known sequence, a zero response beginning 721 clocks (14.42 µs) after the falling edge was still read correctly. A response beginning one clock later was too late in that digital configuration. The presence check samples a point shared by the allowed presence timing windows. A malformed pulse covering that one instant can still be mistaken for presence.

At the actual Tiny Tapeout host pin boundary, the standard Python loader and the simulated device agreed on `28aa5533cc0180aa` with two different serial clock rates. Separate tests rejected a corrupt CRC, detected an absent target and aborted on a host deadline. Each successful waveform contained one reset and 72 bit-slot pulses. This is an end-to-end functional simulation.

A separate host-port test returned 64 distinct 32-bit IDCODE trials (seed 70801), with all 16 initial TAP states, variable TDO launch delay and different host service rates. It also rejected stuck-high and stuck-low TDO. Each completed scan reached Idle after 43 full TCK cycles and exactly 32 DR shift edges. The IDCODEs are test-fixture values. No access to the FPGA's physical configuration TAP was required.

Actual post-route gate replay, when recorded, uses `gl_traces.py` to generate run-length-compressed public-pin transactions after the independent host/device scoreboards have passed. The [four-state replay bench](gl_replay_tb.sv) then supplies those external inputs to the independently compiled netlist and compares the 24 visible output, GPIO data and GPIO-enable bits on every clock. See the main progress record for the tested netlist, tool versions and timing limitations.

Fourteen intentional program mutations provide negative controls for the peer scoreboards. Run `python3 -B -m verification.mutations --library runs/verification/v3/engine.so`. Each unmodified image passed before introducing a single program change. The checks distinguished a missing UART stop check, changed CS/data release ordering, a one-clock SPI timing error, reversed shifting, a missing I²C stretch wait, a too-short low period, the wrong final ACK, too few JTAG reset edges, an incorrect TAP exit, and two invalid 1-Wire waveforms. These are selected faults, not an estimate of overall coverage.
