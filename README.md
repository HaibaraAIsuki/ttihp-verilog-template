# PPE-1 V10 · Four programmable timing engines

PPE0 through PPE3 can each use the B601 guard and table instructions. All start in ordinary mode. V10 uses one RV32I controller, the original pin interface, six single-port SRAMs, an 8 × 4 outline and a 50 MHz reference clock. Reset or deselection requires a full reload.

Start with the [V10 comparison](docs/V10.md), the [programming contract](docs/Programming.md) and the [engine reference](docs/Engine.md). The [2+2 release](https://github.com/HaibaraAIsuki/ttihp-verilog-template/blob/31c4024ff537c6acdb2c0fb8d26d564d4a80f3fa/README.md) is preserved separately. A valid B601 selection on PPE2 or PPE3 now succeeds. Firmware that relied on a fault there must change.

V10 checks execution bounds before a guard redirect, hides a failed writer from subsequent mailbox reads, holds routed push-pull data through release and blocks misaligned CPU data requests before they reach the bus. A misaligned JAL or JALR also preserves its destination register. [Verification and limitations](docs/V10-verification.md) describes the proofs, finite tests and FPGA comparison. The [physical implementation](physical10/README.md) is specific to this netlist.

The [matched hardware experiment](docs/V10.md#hardware-comparison) reached 555,556 B/s at peak and 510,204 B/s with an extra low clock on **both** V10 and a tuned 2+2. V10 serves 128 values on all four lanes from a shared program design. The tuned ordinary engines each hard-code four values. The [stronger control](experiments/v10/control/README.md) also measures the different startup and abort costs.

## Design history

V9.3 combines three cycle-preserving changes to command dispatch, instruction fetch and Ethernet transmission. The board profile remains at 50 MHz. See [the V9.3 changes and verification instructions](docs/V93.md).

V9.2 accepts a bounded reduction in the digital receive preamble at both MAC rates. The MAC locates the delimiter, preserves the prefix as received and checks frame length and CRC from the destination address. A host must find the delimiter before packing bytes. See [the receive contract](docs/Programming.md#streaming-and-digital-rmii) and [the public-pin regression](test/test.py).

V9.1 added four single-writer mailboxes and independent reader update flags. It preserves the C+ top-level ABI, one RV32I controller, four independently programmed engines and six SRAM macros. [V9.1 programming and tests](docs/V9.md) describes the new group trigger and byte operations. The [digital role matrix](SCOPE.md) describes the inherited regression workloads. Use separate fresh checkouts for check.py and replay.py. Verification is revision-specific. No board or silicon qualification is implied.

Review extracted margins, SRAM geometry and minimum input delay assumptions before hardware use.
The historical demo loader under `experiments/v8` assumes idle exclusive ownership.
A rejected command can leave an old seal visible to that client. The
[V10 SDK](sdk/ppe.hpp) checks the length, access and START fault before reporting
success. See the [client tests](verification/retirement/sdk). Keep exclusive ownership
throughout a program change.

## Local checks

For a single review of the V10 proof and measurement records run
`python3 -IB verification/audit.py` with Python 3.12 and a C compiler.
See [the verification guide](verification/README.md) for the solver
replay and [hosted GDS instructions](verification/implementation/README.md#github-actions-identity-check).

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

The two original pin tests boot a real 4 KiB image via the public interface and check PPE, streaming, digital 10/100 RMII and return to PPE. The cocotb suite includes a bad CRC and retry, mailbox and launch tests, all four B601 selectors, a trapping misaligned write and two four-channel SPI programs. The checked-in images avoid a cross compiler during ordinary tests. To rebuild them and run the extended checks, use the commands below with [the required tools](docs/V10-verification.md).

    make -C test check-v10-images
    python3 -IB verification/v10/software/test_images.py
    python3 -IB programs/v10/build.py --with-pair /tmp/v10-images
    bash verification/v10/run.sh /tmp/v10-formal
    python3 -IB verification/v10/spi/run.py /tmp/v10-spi

Use fresh output directories. Supply the pinned PDK for the IHP macro proofs. The netlist replay additionally needs the exact synthesis, floorplan and final views from one hardening run.

## SRAM supply routing

The parent build failed on 66 Metal4 obstruction crossings. Fifty VPWR stripes
are now split at the SRAM power-pin gaps. Internal segments connect through
row straps. Only full-height stripes remain external power ports. The project
checks both supplies after extension and retains the stock power-grid checker.

LibreLane 3.1.0.dev8 selects a corner before invoking its STA report hook.
The hook supplies that scene to zero-argument multi-scene power reports.
All three timing corners remain configured.

V10 verifies its SRAM terminal, delay and placement plans against the live post-global-route design before applying them. A change to RTL, tool revision, timing constraints or placement can require new plans. Check routed timing, electrical limits, power connectivity, DRC, LVS, antennas and Tiny Tapeout precheck for the exact build in use.

See [controller and SDK](docs/Programming.md), [engine ISA](docs/Engine.md) and [verification](docs/Verification.md).
