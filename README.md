# PPE-1 V8-C+ SRAM grid validation

Start with [the offline replay instructions](REPLAY.md) and the [40 digital roles](SCOPE.md).
Extract separate copies for check.py and replay.py. Both use the root src directory.
All four PPEs are present. This update changes the physical flow only.
The production file list excludes simulation peers. The official workflows run on push. This branch is for validation only.

The archived local precheck and functional gate runs used an earlier source package.
They do not qualify this combined archive. No hosted checks or FPGA results are claimed.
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

Both tests boot a real 4 KiB image via the public interface and check PPE, streaming, digital 10/100 RMII and return to PPE. The 100 case permutes both nibbles. The cocotb check also exercises a bad CRC and retry at 10. See docs/info.md and test/fixtures.json.

## SRAM supply routing

The parent build failed on 66 Metal4 obstruction crossings. Fifty VPWR stripes
are now split at the SRAM power-pin gaps. Internal segments connect through
row straps. Only full-height stripes remain external power ports. The project
checks both supplies after extension and retains the stock power-grid checker.

LibreLane 3.1.0.dev8 selects a corner before invoking its STA report hook.
The hook supplies that scene to zero-argument multi-scene power reports.
All three timing corners remain configured.

Global routing reserves 10 percent of capacity. The 20 percent control
failed with 155 overflow units. The isolated 10 percent replay reached
zero overflow. Detailed routing and signoff require independent results.

The first physical edit adds 459 noninverting buffers at 453 SRAM
terminals and increases the drive strength of three gates. After the
router repairs antennas, a second edit splits one net with nine loads
into groups of seven and three including the new buffer input. It retains
the original diodes, strengthens two existing buffers on half-cycle paths,
and restores local guide pairs lost during incremental
global routing. Detailed routing and antenna repair run again.

Both edits check the predecessor database, DEF, netlists and constraints.
Four synthesized names contain a workspace path. The guard normalizes
those names in temporary copies only. Unexpected changes stop the flow.
The strict electrical check requires nonnegative setup and hold margins,
zero electrical violations at each of three cell corners, zero router
and antenna errors, and zero disconnected pins.

The standalone gate comparisons use functional models without SDF.
The flow rejects illegal overlaps and requests stream-out XOR. Separate Magic and KLayout
DRC stages remain disabled in this research profile. Inspect the Tiny Tapeout
precheck and full reports before evaluating readiness. Gate simulation needs
the PDK and an external netlist. The viewer workflow may publish a layout.
At 50 MHz the rising-to-falling path is sensitive to clock duty cycle.
An isolated post-route sweep used 48%, 49%, 50%, 51% and 52% high time.
Those samples do not guarantee operation with an arbitrary clock source.
The timing models cover three cell corners with nominal interconnect.
Full SDF simulation remains unqualified, including asynchronous clear delays.
Human review of the implementation and interface constraints is pending.

See [controller and SDK](docs/Programming.md), [engine ISA](docs/Engine.md) and [verification](docs/Verification.md).
