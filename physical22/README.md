# PPE-1 B601 full75c physical trial

This branch runs the [Tiny Tapeout GDS workflow](../.github/workflows/gds.yaml) from the B601 RTL with updated SRAM coordinates, cell placement, buffer sizing and routing inputs. The tile outline, user pins and 20 ns clock are unchanged. The flow requires no previous layout or checkpoint.

The [flow configuration](../src/config.json) inserts the [project steps](../librelane_plugin_ppe.py) into LibreLane Classic. Project.SetupCTS and Project.SetupGRT apply timing repairs. Project.Isolate checks the mapped cells and sites before it applies the physical plans. Project.Electrical checks extracted timing, fanout, slew and capacitance at three corners. A change to the netlist, tools or floorplan can invalidate the placement plans. Investigate any anchor mismatch before reusing them.

## Local reference

Local full75c reached 56.259% mean active standard-cell occupancy. Peak occupancy in sliding 100 µm squares was 61.202% with at least 5,000 µm² of legal row area and 53.440% with less positive row area. The denominator is legal row area. The numerator excludes filler and decap cells. Across 33 local timing samples at 50 MHz with 45–55% high time, the minimum setup and hold slacks were 2.089159 ns and 131.908 ps.

## Hosted verification

Check the GDS, precheck and gate-level jobs for this branch's commit. Compare the extracted final directory from the matching hosted artifact with the local reference.

~~~sh
python3 -B physical22/check.py runs/wokwi/final
~~~

Adjust the directory to the artifact location. The comparison ignores GDS timestamps and SPEF date lines. If the views differ, repeat the measurements for the hosted implementation. The comparison alone cannot establish hardware behavior. Independent human review remains pending.
