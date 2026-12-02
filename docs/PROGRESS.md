# Verification and implementation record

## Timed prototype session, 2026-12-03 (Shanghai)

The previous V4d core SHA-256 is `c8384834d3d53240f06e0ed2f93cfb80c4e1867cee728865edc16811ed7dbf0d`. See [candidate results and known limitations](RESULTS.md), [hardware evidence](../fpga/evidence/board-summary.json), and [physical implementation](PHYSICAL.md).

The previous integrated V4c core has SHA-256 `07b8f95ed76ac5279d24945e6650d5fc6503431d82ff0e98d507a1c7caa23ea2`. Silicon does not yet exist for this design. FPGA runs use a synchronous on-chip FPGA memory; ASIC runs use the IHP macro. See [protocol test methods](../verification/README.md), [the physical design notes](PHYSICAL.md), and [the chronological record through V3](history/early-PROGRESS.md).

| Revision | Change and observed result | Limits / consequence |
|---|---|---|
| V1 | The integrated wrapper first passed two host-pin simulations. FPGA functional transfers passed, then timing measurement exposed I²C periods of 498/123 rather than the required minimum 500/125 ticks on register reads. Add two low clocks. 384 corrected board cases passed. | A decoded byte did not imply a correct bus rate. The [first public GDS workflow](https://github.com/HaibaraAIsuki/ttihp-verilog-template/actions/runs/46945006214) is revision specific. |
| V2 | Conditional input branch and FAIL let ordinary I²C NACKs finish a proper STOP. The board passed 236 cases including 36 mid-transfer disturbances. | A peer holding SCL low prevents a guaranteed STOP. [Actual FPGA trace](evidence/v2-i2c-nack.json) and [waveform](figures/i2c-nack.svg). |
| V3 | Two-byte queues remove per-byte restarts. A 678-case board campaign and a frozen, seeded 14,880-case run passed. RTL and IHP mapped functional cells matched the model across 1,043,159 edge comparisons each. | Queue depth and host service bound still matter. [Public GDS workflow](https://github.com/HaibaraAIsuki/ttihp-verilog-template/actions/runs/46946328062). |
| V4a | One IHP 256 × 16 SRAM and resident program windows. Local GDS, LVS, six gate tests and ten TT prechecks passed. | One SRAM output cap warning remained; see subsequent layout variants. |
| V4b | Explicit PARK and cooperative stop/checkpoint. Final implementation passed 845 board cases. A mismatched expected checkpoint timestamp was fixed and rerun with the same seed. | Only firmware placing a checkpoint at a safe boundary can promise a clean stop. |
| V4c | Four-sample per-lane filter and CRC. V4c fixes a late stop request and clears stale return metadata when a bad SEAL revokes the image. The final RTL completed eight public-pin tests with Icarus, plus 1,827,934 model edge comparisons each with portable and vendor RAM. Separate board run passed all 4,096 individual bit-flip rejects and the positive control for one full image. | The CRC is an upload check. Digital filter tests exclude analog metastability and physical bus rise time. |

Local physical-release GDS uses the core above and the baseline macro location. Eight tests passed on its extracted functional netlist using IHP cell and macro models. Independent replay also matched all 24 output, data and enable bits over 336,708 clocks of a 1-Wire transaction and 32,244 clocks of JTAG IDCODE. These are zero-delay functional checks; extracted setup/hold analysis is recorded separately.

The production host loader, linker and public pins also ran together under Verilator. Forty image load/switch/corruption campaigns at seed 19716 passed across 2,371,467 system clocks. The six-program illustration includes four protocols plus alternate UART roles and pulse decoding. Changes to example firmware can alter its size.

## Reproduction

Use a fresh output directory when retaining a particular result. Record the bitstream digest and test seeds alongside its actual traces. Avoid configuring or driving a physical board when reproducing in software.

```sh
python3 -B -m unittest verification.test_assembler verification.test_resident
(cd test && make -B && python -m cocotb_tools.check_results results.xml)
(cd formal && sby engine.sby && sby host.sby)
python3 -B formal/check_sram.py --help
bash verification/build_host.sh
python3 -B -m verification.host_campaign --library runs/hostlab/host.so --rounds 40 --seed 19716
```

The [formal inputs](../formal/) and [independent peers](../verification/) describe scopes, assumptions and edge cases. An initial reset edge is assumed. The SRAM may start arbitrary. Bounds on reachability traces are separate from induction proofs. Bypassing the outcome check in the official cocotb job can conceal a failure. Treat GDS, precheck, functional gate simulations and viewer deployment as separate results.

## AI and human review

The owner set the learning and competition objectives, identified the target board, authorized a public development branch and set the test window. AI drafted the candidate RTL, assembler/linker, host driver, program examples, reference models, formal properties, test fixtures, physical scripts and documentation. AI executed local and board runs and inspected the results. Independent checking here refers to separately implemented decoder/model/test logic. These results do not imply an independent human audit. Final ISA, memory, pinout, roles and entry submission remain for owner review.

The V4d local release passed ten ordinary RTL tests with Icarus 12/cocotb 2.0.1, the same ten tests on the extracted functional netlist with the official Icarus 13 release/cocotb 2.0.1, and all ten Tiny Tapeout precheck items on that GDS. [Machine-readable evidence](evidence/v4d-local.json) names the outputs, tests and inputs. Earlier local gate attempts using Icarus 12 left some PDK delayed pins unknown. A development cocotb/Icarus 14 pair printed ten passes but crashed on simulator teardown. Those command runs do not count as passes. We reproduced the CI tool combination by extracting Tiny Tapeout's Icarus 13 package into a private build directory and checking the test XML and exit status.

The RC test fixture first applied a supposedly temporary clamp longer than the firmware's 512-observation deadline. We bounded the temporary case and kept a separate permanently held test. An assembler fixture initially imported the latest I²C source for a historical V2 file; it now references the preserved V2 generator. Both failures remain distinguishable from the actual old firmware STOP defect.

## V5 memory activity

The integrated V5 core SHA-256 is `bb4bba10f4f6c0c0ae3a09b57cd017d92414a020c7f0f6d901965324b839a724`. The only change to the normal program contract is internal. Held words remain available from the SRAM output latch without another read. The local GDS passed all ten TT prechecks, and its extracted netlist passed the ten public-pin tests with Tiny Tapeout Icarus 13 and cocotb 2.0.1. Native V5 and V4d generated identical public traces over 783,792 clocks across four long captures, including a 411,242-clock seven-program session. Strict replay of the same vectors also passed against the V5 routed netlist. The complete January competition entry is still subject to owner review.

## V6 candidate and four-state reset regression

The owner selected V6 as lead with V5 held at c83a61123746. V6 core SHA-256 is `fb26ee0471b2079c695949da9a45830f387996b7f8be6564b8a6b1d7e2643dae`. The preferred wrapper hash is `da73fd4e05c50aca8ed6edb9781bfd35f3a6db2ea08947bf755b1a98130a4938`. The experimental core and retained historical sources are not listed as extra top-level ASIC sources in info.yaml.

| Local trial | Distinguishing observation | Disposition |
|---|---|---|
| Original V6, unguarded wrapper | One slow-corner SRAM output exceeded 0.064 pF. All old legal opcode cases stayed compatible in the binary equivalence checks. | Keep as a diagnosed experiment. |
| V6 with moved SRAM and more repair margin | Corrected capacitance and timing. Five strict functional traces passed on two four-state simulators. It still requires select loss to span an active clock to revoke the context. | Additional fallback. |
| First two-stage guarded wrapper | All three timing corners and output-enable masking passed. All twelve gate simulations failed. In the mapped four-state simulation, word-count bit 1 and CRC bits remained unknown through reset. A binary register-equivalence proof cannot rule this out. | Reject this layout. |
| Separate word-count process | The three-word checksum was still unknown in functional gates; changing just the count update did not qualify it. | Reject this layout. |
| Raw reset jointly gated with qualified release | The 276-word cold-start, checksum and execution test passed. All twelve Icarus 13 port-level simulations then passed on the mapped netlist and again after routing. The initial 10 ns FPGA fixture pulses and digital limits are recorded separately. | Preferred V6 build. |

The single-run full-circuit UART service campaign used `python3 -m verification.uart_service` against the corresponding Verilator Tiny Tapeout top. Seeds 41209/41210 produced 704 challenged intervals and 59,319,124 engine clocks across two rates. The independent peer checked all 512 replies and 192 deliberately ignored malformed requests or pulses. No host frame was sent between the first START and final REQUEST at each rate. See [results](RESULTS.md).
