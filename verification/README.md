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

The two V4c local post-route candidates named `physical-release` and `physical-center` both passed these additional four-state functional gate replays. Each netlist matched all checked outputs for 32,244 IDCODE clocks and 336,708 1-Wire clocks. Icarus used the IHP CMOS5L standard-cell, UDP and 256 × 16 SRAM behavioral models. No SDF was annotated. The netlist SHA-256 values were `a4d1639911ba672483d18e6b37302c8161b91e40ec7eb5387da0d2da7072669a` (release) and `a147f580bd2b6e10ff13b194acae2c7d22251d03c7785a0f8fad22039d19b2d0` (center). The JTAG and 1-Wire stimulus vector SHA-256 values were `426776fcab1f42826cd5decd7dcc2fb4233917c856964e6f6469dea3d69ccacc` and `d48c5155c765d6bfb7257ae9716a8e88f7e9cd507fc412a023497ffdced285d5`.

```sh
bash verification/build_top.sh runs/verification/top-v4c experiments/sram_c/ppe_engine.v experiments/v3/project.v
python3 -B -m verification.gl_traces --library runs/verification/top-v4c/top.so --out runs/verification/replay --checked
# Set PDK_PROCESS_DIR to the pinned ihp-sg13cmos5l directory.
bash verification/replay_netlist.sh "$NETLIST" "$PDK_PROCESS_DIR" test/sram_model runs/verification/replay
```

### Released-pin observations

The physical output contract compares all dedicated output bits, every GPIO enable, and data on each enabled GPIO. A disabled driver disconnects the raw output latch from the pin. The v4d experiment can preserve that latch's former value to separate data changes from enable deassertion. A valid high-impedance release can consequently disagree with v4c on an unconnected internal data value. The replay bench reports the number of such cycles and a lane mask separately. Pass `+STRICT_RAW` directly to the compiled replay when both designs promise the same raw internal behavior. A mismatch in enable, driven data or a dedicated output always fails. Static timing and an external measurement are still needed to characterize pad-level skew.

### Symbolic SPI verification and negative controls

The [bounded SPI harness](formal_spi/check.sv) loads the actual assembled program into the complete RTL using its command port. An independent peripheral samples MOSI on the selected clock edges and independently schedules each MISO bit. The host and peripheral bytes are arbitrary and independent. Reset precedes loading, the host is quiescent during the frame, pins have ideal digital bias and the filter is bypassed. A transfer must select exactly once, generate sixteen clock transitions separated by 25 clocks, deliver both bytes in order, deassert select and release the pins. There are 548 checked time steps.

With the [V4c engine](../experiments/sram_c/ppe_engine.v), BTORMC passed all four modes for any per-bit additional launch lag from 0–22 clocks after the peer's clock-edge observation. In this synchronous peer, observation and updating MISO add an initial clock relative to the DUT pin transition. Allowing 23 additional clocks yielded a mode-0 counterexample. An intentionally reversed MISO sampling instruction also yielded a counterexample. The complete mode-0 transaction with different bytes and a 21-clock lag reached its cover at step 546. The first monitor incorrectly retained an arbitrary pre-reset chip-select sample and reported an impossible deselection immediately after reset. Clearing the monitor's preceding levels on reset fixed this testbench error without changing the core.

```sh
source ~/opt/oss-cad-suite/environment
for mode in 0 1 2 3; do
    python3 -B -m verification.formal_spi.run "$mode" --revision v4c --lag-max 22
done
python3 -B -m verification.formal_spi.run 0 --revision v4c --task cover --lag-max 21
```

These are bounded full-frame protocol checks with a specified digital peer. They do not prove arbitrary SPI programs, asynchronous analog timing, or an indefinitely running stream.

## Additional digital timing checks on V4d

The updated SPI full-frame bounded checks passed all four modes on V4d at the same 0–22-clock additional lag. [UART RX](formal_uart/check.sv) fixed the first falling edge and allowed arbitrary payload, 425–443 clocks independently per bit, an immediately following start, and arbitrary chatter between all timing windows in which a bit is guaranteed stable. While the sender may jitter independently, it must stay at the specified value in each interior. Each checked frame completed and matched its byte with relative arming offsets 0, 31, 501, 504, 505 and 506. Offset 507 yielded a start-timeout counterexample. Offset is relative to the harness's `WORDS+7` anchor, not the raw WAIT operand. Byte 0x5a reached the arm-31 cover. These are bounded proofs of one complete frame.

An independent [16-state JTAG TAP](formal_jtag/check.sv) accepted all symbolic starting states, independent host/target bytes and independently varying TDO launch lags of 0–22 additional clocks with the complete IR4/DR8 image. The 1,533-step BMC required five reset clocks to work from any TAP state, exactly one four-bit IR update to instruction 2 and one eight-bit DR update, both correctly ordered bytes, TCK half-period at least 25 clocks and an exit to Run-Test/Idle. Increasing the lag allowance to 23 or removing one reset clock generated counterexamples. The cover reached Pause-IR at power-up followed by a completed transaction with different payloads. As in SPI, the synchronous monitor contributes one observation/update clock, so a physical wire test must state its own edge reference.

```sh
source ~/opt/oss-cad-suite/environment
python3 -B -m verification.formal_uart.run --revision v4d --arm 506
python3 -B -m verification.formal_uart.run --revision v4d --arm 31 --task cover
python3 -B -m verification.formal_jtag.run --max-lag 22
python3 -B -m verification.formal_jtag.run --max-lag 19 --task cover
```

In a separate [UART sweep](margins.py), all 256 bytes, four quantized sender phases and two jitter patterns were tested at 13 average bit periods for each of 9600 and 115200 baud. In 53,248 two-frame trials, all ±2% cases completed correctly. At −5.5% bit period every trial failed. The other excursions are stress measurements for the specified model and clock, not guaranteed baud-tolerance limits.

## Bus-clear peer and false-positive controls

`python3 -B -m verification.i2c_recovery --library runs/verification/suite/v4d/engine/engine.so` passed 472 directed pin-level cases and detected ten intentional firmware mutations. The controller never actively drove high. The peer exercised 100 and 400 kHz, bypass and filtered inputs, release during either phase of every one of the nine recovery pulses, stretch on recovery clocks and STOP, delayed final SDA, an idle bus, initial SCL held low, persistent SDA, and a late ninth-clock release. It independently counted resolved edges and checked minimum low, high, period, STOP setup and post-STOP bus-free times. Deliberate controller STOP was checked separately from an SDA rise caused by the target itself. A timeout can release the lines without a valid protocol ending.

Without stretch the recovery rising-edge spacing was 503/128 ticks for the standard/fast images, or 506/131 with filtering. At the modeled SCL release phase, 509 extra ticks passed and 510 failed with bypass, or 506 passed and 507 failed with filtering. A permanently low SDA produced nine rising recovery edges, zero controller SDA drives and FAULT at 5,042/1,667 ticks with bypass or 5,069/1,694 filtered. Each image is 25 words. On an otherwise idle digital bus the controller made no transitions. See the [separate firmware contract](../programs/README.md#i²c-bus-recovery). An external electrical short is outside the controller's ability to repair.

## JTAG timing improvement and integrated image

`python3 -B -m verification.jtag_margin` runs an independent TAP twice. The first pass records real shift-edge times. The second drives the inverse of each required bit except in the interval [TCK rise − setup, TCK rise), including inversion exactly at the rising edge of the last bit. It verifies the TAP register updates, eight data bits and final state as well as the returned byte. Among 220 old/new, filtered/bypass, setup-window and data cases, the old image required 5 or 8 clocks before the edge and the 49-word image required 1 or 4. Five patterns included all-zero, all-one, alternating and asymmetric data. The board team's separately timed PL peer measured the same four boundaries in 200 cases. This uses digital internal FPGA interconnect.

[The system test](resident_system.py) loads one 253-word image with upload CRC `0xbedb` and changes the selected program without reloading SRAM. It checks good and bad UART RX, mode-3 SPI with delayed MISO, I²C register read with stretching, a physically modeled STOP clamp, PARK with the bus still stuck, a separately selected ninth-pulse recovery, a JTAG IR/DR scan, the 1-Wire ROM and CRC, and a 32-bit JTAG IDCODE. The seven windows occupy words 0–9, 10–26, 27–90, 91–139, 140–164, 165–212 and 213–252. During each run there is one active execution context. The loader, window selection, status and FIFO use only the public Tiny Tapeout interface.

The post-route `physical-pad-aligned` netlist SHA-256 was `19adc4847b31495e1916d39d44dc78fe3b1c24c075747d589c5853818907f1cc`. The complete resident-system replay matched all 24 native V4d raw/dedicated/enable bits for 411,242 clocks. Its RLE trace SHA-256 was `d4d0122b84257ecdb6ec85972aacc7a6646e8042afeb85760fb4cc05dd025a49`. Earlier independent IDCODE, 1-Wire and dedicated release runs also passed for 372,550 clocks on this netlist and the `physical-pad-margin` variant (netlist `80358388f240b73acc3c83362c8e40f7c78202d331f2fd8a33836e55b5e8f2c1`). Against the older V4c traces, the two larger transfers and every physical enable and driven value matched. The high-data release control produced one expected disabled-raw-data difference on lane mask 0x05. This is four-state functional GLS using the PDK's I/O, standard-cell and SRAM simulation models. No path delays were annotated in these runs. The system Icarus 12 reported undriven delayed clock inputs and unknown values from the first reset edge; the tested OSS CAD Suite Icarus 14 build handled these models.

```sh
source ~/opt/oss-cad-suite/environment
python3 -B -m verification.resident_system --library runs/verification/suite/v4d/top/top.so \
    --trace runs/verification/resident-system/combined.trace
bash verification/replay_netlist.sh "$NETLIST" "$PDK_PROCESS_DIR" test/sram_model runs/verification/resident-system
```

The [offline workbench](../programs/workbench/README.md) reused the cycle reference with no new ISA implementation. The [standalone differential](workbench.py) compared all exposed engine status, result, raw GPIO, enables, FIFO status and FIFO head at each setup and execution edge. On the V5 engine, 276 cases matched for 80,673 edges with seed `0xb311ca`. The cases covered 256 different external sensor bytes and legal strobes, filter on/off, false or missing strobes, open-drain sharing, opposing push-pull drivers, full/empty queues, reset, PARK, ABORT, high SRAM addresses, a malformed instruction and an unbounded wait cut off by the workbench budget. The command-line test checked the example, five invalid CSV fixtures, the result and deadline exit statuses, and the generated VCD with vcd2fst.
