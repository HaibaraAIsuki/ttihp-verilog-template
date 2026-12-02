# PPE-1 verification results

This record covers one experimental ASIC and its FPGA prototype. The baseline clock is 50 MHz. The protocol engines in the test fixture are independent digital partners. They do not appear in the ASIC. The final silicon and an external wired peer have not been measured.

## Four programs, one engine

| Family | Workload and adverse cases | Evidence boundary |
|---|---|---|
| UART | Transmit and receive 8N1, back-to-back frames, full byte range, jitter, false start, missing stop and queue pressure. A bounded check of the actual 115200-baud receive image covers any byte under its stated timing envelope. | Start windows, queue service and clock budget apply. No parity, simultaneous TX/RX or cable-level characterization. |
| SPI | Controller and peripheral programs, modes 0–3, malformed or interrupted selects, setup delay and missing clocks. The controller's exact assembled image was checked with symbolic TX and RX and independently delayed input bits. | The default controller drives a 1 MHz clock. Firmware edge polling sets a lower peripheral speed limit for longer or noisier response paths. |
| I²C | One-byte target, single-controller write and repeated-START read at 100/400 kHz, negative ACKs, stretch, lines stuck before START or during STOP, and a separate nine-clock bus-clear program. | Open drain requires pull-ups. The digital target and a separate RC threshold simulation exercise distinct conditions. No multi-controller arbitration or certification of a physical bus. |
| JTAG | Reset convergence, IR and DR shifts, first/last-bit timing, Pause and Exit2 states, late TDO, and a 32-bit reset-default IDCODE example. | These programs act as a controller for a known single-device chain. The board's download TAP is separate. |

Sixteen-bit instruction words implement these behaviors using the same masked GPIO, timed wait, sample and branch instructions. A 48-word 1-Wire READ ROM program was added after the original four demonstrations. It uses the existing core to read eight bytes from a model of an externally powered DS18B20, with family and CRC checks on the host. It does not measure temperature. See the [programs](../programs/README.md), [waveforms from the actual Zynq](../fpga/evidence/waveforms.html), [board test catalog](../fpga/README.md), and [formal and simulation inputs](../verification/README.md).

## Defects that changed the design

* Early I²C register reads decoded the expected bytes, but measured clock periods were two ticks short at both rates. We corrected the low period and added independent timing checks.
* When a target refused a byte, early firmware could release the bus without issuing STOP. Later firmware completes STOP before reporting the NACK when the bus allows it.
* A peer can acknowledge an entire write and then hold SDA low at STOP. The early firmware could report success. The revision waits for the **observed SDA high**, starts its bus-free timer then, and faults if SDA stays low. One redundant operation was removed to retain the 64-word register-read image. In 192 paired runs on the Zynq, the old 400 kHz example could report DONE 25–27 clocks before an injected late STOP, while the corrected image reported it 77–81 clocks after the observed STOP in those matched cases.
* An earlier sequencer could change GPIO data and output enable on the same edge when ending a transfer. In 100 paired FPGA scenarios, the old core made simultaneous changes on at least one lane in 67 scenarios. V4d made none in that sample. Real project-pin route delays predict 18.48–19.89 ns of separation on the qualified release paths. The FPGA sampling interval is 20 ns. External reset, board pads and the shared shuttle mux lie outside that delay estimate. See the [board comparison](../fpga/evidence/release-comparison.json) and [routed timing ranges](../experiments/pad_release/aligned-route.svg).

## Independent host and bus models

The portable [C99 driver](../tools/c/README.md) was compiled from the same source intended for a future microcontroller port. Four seeded campaigns (7193, 16983, 37427 and 58027) performed 256 load, corrupt, recover, switch and FIFO scenarios with jittered 4–17-clock host dwells. A separate wire decoder scored all 128,700 frames across 54,722,288 RTL clocks. All 256 intentional single-bit upload errors were rejected. The same C99 code was also exercised on a PC over real USB/JTAG to the Zynq. It ran four protocols from one uploaded image. No physical RP2350 evaluation is claimed. See [the harness](../verification/c_driver.py).

The [RC threshold model](../verification/i2c_rc.py) applies the pull-up model in [NXP UM10204, section 7.1](https://www.nxp.com/docs/en/user-guide/UM10204.pdf). It sweeps independent SCL/SDA rise times up to 1000 ns or 300 ns, digital high thresholds of 50/60/70 percent, filtered and unfiltered inputs, and an injected final SDA clamp. These are synthetic electrical conditions at a 20 ns sampling resolution. On identical seeded inputs the old firmware produced 192 false successful completions on permanent clamps. In the corrected program all 672 permanently clamped cases faulted and no tested successful or NACK transaction ended too early. The shortest observed STOP-to-terminal intervals in the revised runs were 250 and 75 clocks at 100 and 400 kHz respectively. Real pin thresholds, cable capacitance, rise/fall curves and EMI still require measurement.

```sh
bash verification/build_engine.sh runs/rc-lab
python3 -B -m verification.i2c_rc --library runs/rc-lab/engine.so \
  --rounds 4 --seed 29637 --out runs/rc-lab/result.json
```

## Layout and scope

The V4d local layout has 42,090.5 µm² of placed standard cells and one 28,127.1 µm² SRAM inside the fixed 8 × 4 Tiny Tapeout boundary. The three extracted corners have worst setup slack +8.226 ns and hold slack +0.106 ns at 50 MHz. Final route DRC, LVS, max-capacitance, max-slew, max-fanout and antenna counts are zero. SRAM power and ground connectivity were checked after extending the power stripes. The [physical notes](PHYSICAL.md) explain the hard-macro flow and its exclusions.

![Local KLayout rendering of the V4d 8 × 4 macro](figures/ppe1-v4d-layout.png)

Digital simulation and FPGA results demonstrate the documented cases. FPGA and ASIC use different memory implementations. A register-transfer proof has explicit reset, memory and interface assumptions. A bounded transaction check proves its finite witness horizon and stated input model. Zero-delay gate simulation and extracted static timing answer different questions. A complete SDF-annotated dynamic package simulation was **not** obtained. The project still needs owner review and any desired external electrical qualification before final submission.

## V5 regression and FPGA memory comparison

V5 keeps the V4d programming and pin contract. The [power study](POWER.md) compares the exact extracted layouts. V5 closed the 50 MHz target with +8.059 ns worst setup and +0.095 ns worst hold. It has 41,408.2 µm² of standard cells and a 28,127.1 µm² SRAM. The official-style local precheck passed all ten items. Each of the ten register-level tests passed on the final functional netlist. Separate raw trace comparisons covered 783,792 clocks. The V5 board qualification passed 2,283 scenarios and rejected every individual bit corruption in a separately uploaded full image. A live 253-word image was loaded and sealed on the FPGA once, then switched among all seven windows without a reload. Use the [prebuilt image and map](../programs/showcase/) and [FPGA report](../fpga/REPORT.md).

The original Zynq image maps its board instruction store to 16 distributed RAM256X1S primitives. A separately constrained build implements it using one physical Xilinx RAMB18E1. Both variants passed their digital tests. The FPGA event recorder uses a separate RAMB36E1. The ASIC uses the characterized IHP hard macro. FPGA resource names do not describe the ASIC SRAM.

## V6 lead candidate

The final local reset connection combines raw reset/selection with a qualified two-stage release. In the routed design, 41,731.2 µm² of standard cells and 28,127.1 µm² of SRAM fit inside the same 8 × 4 boundary. V6 uses 0.78% more placed standard-cell area than V5 for this particular pair of layouts. At 50 MHz the worst of the three extracted corners has +8.321 ns setup slack and +0.107 ns hold slack. Final LVS, route DRC, maximum capacitance, slew, fanout and antenna violation counts are zero. The initial V6 placement had an SRAM load violation. A later guarded placement passed timing but failed four-state simulation. Neither is the selected layout.

![V6 project layout rendered from the local GDS](figures/ppe1-v6-layout.png)

The final functional gate netlist passed all 12 public-pin tests, including full UART echo with an intentionally wrong staged host byte and mid-clock reset/deselect. An independent cold-start test uploads, checksums, executes and releases three images with 3, 17 and 256 instructions. V5 remains a reproducible fallback. The two builds use the same GPIO pinout; A101 is reserved on V5. See [firmware examples](../programs/README.md).

The [persistent echo test](../verification/uart_service.py) started one service at each baud rate and then held the host interface idle. At 9,600 and 115,200 baud it returned every possible byte at each rate and ignored all 192 false-start, bad-stop and BREAK cases across both runs. The external digital peer supplied per-bit timing variations and long idle gaps. A final cooperative stop released the GPIOs. This program expects the peer to wait for the reply before the next request. The [machine record](evidence/uart-service-v6.json) gives sizes, CRCs, seeds and cycle counts.
