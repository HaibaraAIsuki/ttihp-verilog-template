# Memory activity behind the power estimates

The [service workloads](../README.md#inspecting-all-recorded-pin-values) give
six normal and three wait cases at two rates. The tuned and matched
windows start 183 clocks after FIRE. The older 118-word image and its
compatibility control have a longer warmup after FIRE. This check asks which SRAM macros were actually enabled
and accessed in each clock period of those eighteen traces.

The [VCD reader](ram_events.cpp) locates the six macro scopes and
the clock, enable, read, write, address and BIST inputs by name. It
uses the values immediately before each common rising edge, including
the first action in the recorded window. The [RTL monitor](ram_monitor.sv)
samples the corresponding original logic in a separate Icarus run.
The [checker](ram_trace.py) first compares the complete public pin
trace to the archived vectors. It then requires byte equality between
the two access streams. It also matches the individual SRAM powers
to the total macro group at all three corners.

## What the records mean

Each [record](../../../evidence/v10/ram) has a JSON description and an
XZ-compressed event stream. Each cycle contains six little-endian
16-bit words in the order program, scratch and PPE0 through PPE3.
Zero represents a disabled macro. A read has tag 0x4000, a write has
tag 0x8000 and the low bits give the enabled word address. Disabled
addresses have no effect on the comparison. Data words and byte masks
are outside this encoding. Other checks cover external responses,
CPU transactions and the routed logic.

* With the same release program, all six access streams must match
  between 2+2 and V10 at each rate.
* On the tuned 2+2 and matched V10 runs, compare program enables and
  the exact scratch, PPE0 and PPE1 transactions. The two binaries have
  different code addresses. The last two engines run different images.
* When switching from matched to expanded address ranges, require the
  controller and first two engines to have identical accesses. For each
  enhanced image check the 128 table reads against the expected address
  permutation on its lane.
* With the wait loop, require no enabled scratch transactions and
  unchanged PPE traces. An idle memory can still draw clock and leakage
  power. A count of accesses alone cannot determine its energy.

Use [the physical comparison](../../../physical10/README.md#six-memory-macros)
for the estimates. The two rear macros include both instruction and table
reads. The instance values include internal, switching and leakage power
under the same zero-delay simulation, library corner and extracted load
as the rest of the design. They do not include the FPGA board.

## Reproduce

From the repository root, check the stored access records and totals.
Add `--replay` to recompile V10 and compare its RTL to every archived
post-route stream. With `--reference` give the path to a clean source
tree at 31c4024 to repeat the 2+2 simulations too.

```sh
A=verification/implementation/activity
python3 -IB "$A/ram_trace.py"
python3 -IB "$A/ram_trace.py" --replay --reference "$REF"
```

To capture fresh traces supply the directories of normal and wait
zero-delay power runs, then the corresponding workload directories.
Each power directory must retain the VCD, three logs with full instance
tables and three JSON summaries. Each workload contains vectors.hex.
Run the [activity and wait recipes](../README.md) first. Use distinct
output paths for the two layouts.

```sh
python3 -IB "$A/ram_trace.py" --reference "$REF" --capture \
  "$BASE/power" "$BASE/wait-power" "$O/traces" "$O/wait8" "$BASE/access"
python3 -IB "$A/ram_trace.py" --capture \
  "$NEW/power" "$NEW/wait-power" "$O/traces" "$O/wait8" "$NEW/access"
```

The compact records retain event bytes and the VCD, input and source
hashes. Regenerating the VCD is required to re-extract the gate-level
events and per-instance values independently.
