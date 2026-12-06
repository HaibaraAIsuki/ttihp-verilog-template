# PPE-1 programmable protocol engine

This branch validates the V7 stream-k candidate. See the [pin descriptions](docs/info.md) and the v7_stream_loopback test. Earlier verification records apply only to their stated revisions.

PPE-1 is an experimental entry for the [Jane Street / Tiny Tapeout protocol emulator competition](https://www.tinytapeout.com/competitions/jane-street-tt-protocol-emulator/). Software controls the order, timing, direction and sampling of four digital pins. A host can replace the instruction image after fabrication. The ASIC target uses the Tiny Tapeout IHP CMOS5L template with an 8 × 4 tile allocation.

For a first experiment, assemble a waveform, use the three-wire host port to load it, and watch the pins. The smallest example in the [datasheet](docs/info.md) raises one output, waits, and releases it. The [example programs](programs/) implement UART, SPI, I²C, JTAG, a pulse-width receiver and 1-Wire READ ROM on the same engine. The clock target is 50 MHz. Read the verification record before interpreting rates or scope.

```sh
python3 tools/assembler.py programs/spi.ppe
cd test
make
python -m cocotb_tools.check_results results.xml
```

The simulation requires Icarus Verilog and the packages in `test/requirements.txt`. The template [GDS workflow](.github/workflows/gds.yaml) builds the ASIC layout, runs precheck and runs gate-level tests. The Zynq board has a separate fixture. Only PPE-1 and the Tiny Tapeout wrapper belong in the ASIC.

Start with the [measured results and layout](docs/RESULTS.md), [FPGA waveform recordings](fpga/evidence/waveforms.html) and [board reproduction guide](fpga/README.md). See the [specification](docs/SPEC.md), [architecture](docs/ARCHITECTURE.md), [instruction-set notes](docs/ISA.md), [decision record](docs/DECISIONS.md) and [evidence log](docs/PROGRESS.md). Hardware choices are under owner review. This repository is based on the [official template](https://github.com/TinyTapeout/ttihp-verilog-template) and retains its Apache-2.0 license.

For the larger SRAM candidate, use `python3 -m tools.resident programs/uart_rx.ppe programs/spi.ppe programs/i2c_read.ppe programs/jtag.ppe --hex image.hex --map windows.json` to place four independent programs in one store. Load and seal once. To change protocols, finish the current transfer, select the new window, configure its pins, then START. The [host driver](tools/host.py) implements these operations. See [ASIC implementation](docs/PHYSICAL.md) and [the FPGA case captured on hardware](docs/evidence/v2-i2c-nack.json).

![Actual trace of I²C STOP and release after NACK](docs/figures/i2c-nack.svg)

The [253-word resident image](programs/showcase/) contains seven selectable windows. Rebuild it with `python3 -m tools.showcase --verify programs/showcase`. The [power study](docs/POWER.md) separates routed power estimates from measured FPGA memory read counts.

Start with [the competition write-up](docs/ENTRY.md) for the design story, including a sensor read that produces a UART response entirely in firmware. Use the [offline workbench](programs/workbench/README.md) to supply your own pin events. The owner selected V6 as the lead candidate. The [V5 fallback](https://github.com/HaibaraAIsuki/ttihp-verilog-template/tree/c83a61123746562314bbb9c83d1f9a411365b8f9) is preserved.
