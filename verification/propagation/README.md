# Pin propagation screen

This is a directed cross-check of the post-route digital paths. Use it
with the [extracted STA, precheck and layout audit](../implementation/README.md).
The [pin checker](replay.sv) drives the real gate netlist at 50 MHz,
presents inputs 4 ns after each rising edge and samples all 24 output bits
16 ns after the edge. It also checks for late output events through 19.999 ns
and watches the driven-high to released intervals where the expected data
must stay high. It treats X and Z as mismatches against a known expected bit.

* [vectors.py](vectors.py) recreates the 176,792 cycles of the public-port
  [FPGA comparison](../v10/monitor/README.md), including 92 high releases.
  Its expected values, commands and trace digests must match that experiment.
* [common.py](common.py) uses the exact same 2+2 program, input timing and
  four address domains on both designs. It checks 8,192 response bits
  against the ROM. The 130,327 cycles include 256 groups. Every difference
  in the two RTL traces must be old high data held on a disabled pin just
  after a high drive. All enables and all driven data must agree. The
  [common run](../../evidence/v10/propagation/common.json) counts these events.
* [translate.py](translate.py) reads the timing view for each corner and
  checks instance types, each SDF driver and sink pair and the connection
  to all output ports. The triplet index is first for fast, middle for
  typical and last for slow. Parallel and conditional propagation arcs
  use separate output rise and fall envelopes, taking the minimum at fast
  and maximum otherwise. Zero-delay asynchronous reset-to-Q arcs are
  excluded. The generated probe uses inertial delays with 1 ps resolution.
* [screen.py](screen.py) uses the standard-cell and SRAM functional models.
  The default high times are 9, 10 and 11 ns. The optional control inverts
  a single expected bit at index 9,007 and requires exactly that mismatch.
  The [mapped test](../../evidence/v10/propagation/mapped.json) includes it.

These envelopes simplify path selection. They cannot reproduce every
hazard or bound analog settling. Timing checks, recovery/removal, internal
setup/hold and electrical limits are outside this simulation. The latest
observed transition is specific to the applied vectors and delay model.
Use a full timing simulator with characterized models to investigate cell
timing violations.

## Reproduction

Run the [formal suite](../v10/README.md) first. Set `PDK_ROOT` to the
directory containing `ihp-sg13cmos5l`. Use a clean 31c4024 checkout and
the corresponding final hardening views for each build. The output
directories must be new.

```sh
T=verification/propagation
WORK=/tmp/v10-pin-check
V10=/path/to/v10/runs/wokwi/final
OLD=/path/to/released/runs/wokwi/final
REF=/path/to/31c4024
mkdir -p "$WORK"
python3 -IB "$T/vectors.py" /tmp/v10-formal/edges "$WORK/ports"
python3 -IB "$T/common.py" "$WORK/common" "$REF"
python3 -IB "$T/screen.py" "$V10"/../06-yosys-synthesis/*.nl.v \
    "$WORK/ports/vectors.hex" "$WORK/mapped" --high 10000 --control
for side in fast typ slow
do
    A="$WORK/v10-$side"
    B="$WORK/old-$side"
    python3 -IB "$T/translate.py" "$V10" "$A" "$side"
    python3 -IB "$T/translate.py" "$OLD" "$B" "$side" --release
    python3 -IB "$T/screen.py" "$A/probe.v" "$WORK/ports/vectors.hex" "$A/ports" --jobs 3
    python3 -IB "$T/screen.py" "$A/probe.v" "$WORK/common/v10/vectors.hex" "$A/common" --jobs 3
    python3 -IB "$T/screen.py" "$B/probe.v" "$WORK/common/release/vectors.hex" "$B/common" --jobs 3
done
```

The archived [release](../../evidence/v10/physical/release/propagation) and
[V10](../../evidence/v10/physical/selected/propagation) records include
digests of the input SDF, netlist, probe, models, checker and pin vectors.
