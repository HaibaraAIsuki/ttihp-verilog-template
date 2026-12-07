# PPE-1 V8-C+ unified32 validation

Start with [the offline replay instructions](REPLAY.md) and the [40 digital roles](SCOPE.md).
Extract separate copies for check.py and replay.py. Both use the root src directory.
The three branches refer to post-route fanout repair. All four PPEs are present.
The production file list excludes simulation peers. The official workflows run on push. This branch is for validation only.

The archived local precheck and functional gate runs used an earlier source package.
They do not qualify this combined archive. No hosted checks or FPGA results are claimed.
Review the SRAM overlap warnings and the assumed minimum input delays before hardware use.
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

The eleven Verilog sources match factor01. This candidate verifies
VPWR and VGND after the project extends the SRAM stripes. The stock power
checker is enabled. After global routing the project strengthens one control,
balances hold paths, repairs antenna effects, inserts 386 local SRAM buffers
and splits three nets after detailed routing. Keep all root Tcl and Python files. Four exact ODB guards
reject placement changes pending review. The three-branch route was also reproduced from source in unified32 before the packaging changes. The flow repeats detailed routing and checks extracted electrical metrics. The inherited config digest identifies the older package.

This package has no signoff status. The research configuration disallows global
routing congestion, relaxes the Magic overlap check and disables the Magic and
KLayout DRC and XOR steps. Gate simulation requires the PDK and a supplied gate netlist. PDK, TT tools, GDS and hardware are outside this package. The viewer workflow may publish the layout. Use Icarus 13 for gate models with delayed inputs. Human review of IP, constraints, release scope and submission checks remains open.

See [controller and SDK](docs/Programming.md), [engine ISA](docs/Engine.md) and [verification](docs/Verification.md).
