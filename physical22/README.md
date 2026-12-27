# PPE-1 · Two enhanced engines and two ordinary engines

The hosted flow starts from Verilog. The standard project configuration keeps the 8 × 4 IHP SG13CMOS5L tile boundary, SRAM placement and 20 ns clock. These files supply placement constraints and local modifications to the standard LibreLane Classic flow. No previous database, timing result or layout is an input.

## Sequence

1. The existing Project.Isolate step retains its original SRAM isolation and long-branch splitting. It combines eligible static RESET_B tie-high sources by proximity with at most three sinks per driver and a 24 µm center-to-center Manhattan radius. It places 430 additional non-inverting delay cells from hold.json at register D or SRAM isolation A inputs, then distributes surplus logic into nearby free sites.
2. Ordinary detailed routing and post-route antenna repair produce a fresh routed database. The three refinement steps apply rfine.tcl, rbound.tcl and rfinal.tcl in order. The plans contain 1,141, 17 and 2 edits respectively. They are incremental and some cells move more than once.
3. Each edit checks the instance, cell type and prior coordinates. The Tcl removes existing wires only for incident signal nets, verifies legal placement, and reruns incremental global routing. The installed detailed routing deck runs in full, followed each time by the original post-route antenna repair. Every new step is registered under its own project ID. The standard downstream routing checks, extraction, timing, project electrical checks, stream-out, XOR and LVS remain active.
4. Use the normal GDS workflow and its separate precheck and gate-level test jobs. Search by step name when reviewing logs. The added steps change the later numeric indices.

## Requalification

The ordered moves were measured on this specific 2+2 implementation. A new netlist, tool version, PDK, thread count or floorplan can invalidate them. Do not disable the anchor checks. Recalculate the plans on matched checkpoints when an anchor changes. Retain the external timing budget. Check density over legal row area and exclude filler and decap cells. The research limits are 80% for 100 µm square windows with at least 5,000 µm² of legal row area and 85% for smaller nonzero legal areas.

For a local run or an extracted GDS_logs artifact, run the following read-only comparison from the project root using Python 3.10 or later. Pass the actual final directory if the artifact was extracted elsewhere.

~~~sh
python3 -B physical22/check.py runs/wokwi/final
~~~

This optional comparison reports differences against the local rfinal reference. It strips only GDS timestamp fields and SPEF date lines. Review any changed files and repeat the physical measurements before quoting the reference results. The comparison does not replace the hosted precheck, gate tests, independent timing replay, continuous window check or power-up validation. The nominal 50 MHz duty study used 45–55% high time and nominal extracted parasitics. Its 2.010768 ns minimum setup at 55% is sensitive to RC changes. In a separate hypothetical test, increasing every line resistance and capacitance by 2% reduced this to 1.989916 ns. Shared constant drivers can propagate a forced low pulse to multiple registers. Keep the normal reset and image loading sequence after the supply and clock stabilize.

AI prepared the placement plans, integration and local comparison. Independent human signoff is pending.
