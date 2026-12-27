# PPE-1 B601 · 2+2 protocol engine

PPE0 and PPE1 support the optional B601 profile. PPE2 and PPE3 remain standard. The [2+2 design and physical checks](docs/B601.md) describe the 50 MHz implementation derived from V9.3 ABC. The profile is off by default. Review [the programming contract](docs/Programming.md) before issuing a profile command.

V9.3 combines three cycle-preserving changes to command dispatch, instruction fetch and Ethernet transmission. The board profile remains at 50 MHz. See [the V9.3 changes and verification instructions](docs/V93.md).

V9.2 accepts a bounded reduction in the digital receive preamble at both MAC rates. The MAC locates the delimiter, preserves the prefix as received and checks frame length and CRC from the destination address. A host must find the delimiter before packing bytes. See [the receive contract](docs/Programming.md#streaming-and-digital-rmii) and [the public-pin regression](test/test.py).

V9.1 added four single-writer mailboxes and independent reader update flags. It preserves the C+ top-level ABI, one RV32I controller, four independently programmed engines and six SRAM macros. [V9.1 programming and tests](docs/V9.md) describes the new group trigger and byte operations. The [digital role matrix](SCOPE.md) describes the inherited regression workloads. Use separate fresh checkouts for check.py and replay.py. Verification is revision-specific. No board or silicon qualification is implied.

Review extracted margins, SRAM geometry and minimum input delay assumptions before hardware use.
The example loader assumes idle exclusive ownership. A stale seal after a rejected command
can mislead the example client. Do not use it for concurrent or untrusted control.

## Local checks

Check the manifest and run the independent digital peer with Python 3.10+ and Icarus Verilog from this directory. No PDK, cross compiler, network or original workspace is required for the direct RTL test.

    sha256sum -c MANIFEST.sha256
    python3 -I -B test/smoke.py

To regenerate the two frozen inputs with the GNU RISC-V bare-metal toolchain (GCC 13.2.0), run the command below. Toolchain differences may change the binaries. The script checks both images and leaves the originals intact.

    python3 -I -B sdk/firmware.py

For the cocotb path use the dependencies in test/requirements.txt and an Icarus installation.

    cd test
    make clean
    make
    python -m cocotb_tools.check_results results.xml

The two original pin tests boot a real 4 KiB image via the public interface and check PPE, streaming, digital 10/100 RMII and return to PPE. The 100 case permutes both nibbles. The cocotb check also exercises a bad CRC and retry at 10. The b601_pair case checks the enhanced pair and the rejection path on ordinary engines. See docs/info.md and test/fixtures.json.

## SRAM supply routing

The parent build failed on 66 Metal4 obstruction crossings. Fifty VPWR stripes
are now split at the SRAM power-pin gaps. Internal segments connect through
row straps. Only full-height stripes remain external power ports. The project
checks both supplies after extension and retains the stock power-grid checker.

LibreLane 3.1.0.dev8 selects a corner before invoking its STA report hook.
The hook supplies that scene to zero-argument multi-scene power reports.
All three timing corners remain configured.

V9 computes a fresh SRAM buffer plan from the post-routing placement before detailed routing. Three-corner electrical checks remain mandatory. Tiny Tapeout precheck performs KLayout DRC. Gate simulations are functional. Review setup and hold at the intended clock and I/O constraints before board use.

See [controller and SDK](docs/Programming.md), [engine ISA](docs/Engine.md) and [verification](docs/Verification.md).
