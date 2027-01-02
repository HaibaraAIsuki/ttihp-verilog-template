# Static voltage loss under the measured activity pattern

This experiment estimates the DC voltage loss at each instance for the
same active windows as the [energy calculation](../README.md). It assumes
an ideal external supply, the source locations and resistance model in
the pinned OpenROAD export, and a constant load at the nominal voltage
for each library corner. It excludes package inductance, on-chip
transients, thermal feedback and electro-migration lifetime. The body
of evidence for physical qualification still includes the default
flow IR report, DRC, LVS and the Tiny Tapeout precheck.

## Calibration and failure diagnosis

At the fast corner on the tuned 2+2 peak vector, the accurately summed
load was 17.940676 mW. The printed power line read 1.80e-02 W. The order
of single-precision addition matters. Accumulating the instance powers
in reverse order of the terminal report also prints 1.80e-02 W.
Reordering the explicit assignments did not change the terminal CSVs.
Use the original high-precision instance sum for all calculations.

A larger discrepancy emerged from a separate control. With **every**
explicit instance power set to zero the printed total was zero but the
solved worst losses were 2.23 mV on VPWR and 0.480 mV on VGND for that
corner. With explicit loads the raw values were 2.92 mV and 1.05 mV.
The exported deck contains nonzero currents even at zero explicit load.
The solver reproduced the raw result with the deck currents. Treating
the raw loss as the workload-only value would count an extra load.

Use [grid.py](grid.py) to collect a zero control and a loaded run against
the identical final ODB, libraries and voltage. [grid_solve.py](grid_solve.py)
does the following separately for each rail.

1. Parse the exported resistors and fixed-voltage sources. Factor the
   conductance matrix with the source nodes held at zero **loss**. Check
   the background solution against the zero-control CSV, accounting for
   current sources printed to four significant digits and voltages to
   the nearest microvolt.
2. Discard those background currents for the workload solve. Inject each
   measured instance total divided by nominal VDD. Split each SRAM load
   equally across VDD! and VDDARRAY! and apply the full return current
   to VSS!. This division follows the tested tool model. A measured
   internal SRAM current partition is unavailable. Accumulate coincident
   exported terminal names at one node. Track the count. Only small
   negative diode residuals in the Liberty reports are clipped to zero
   for this load calculation, with every correction retained in watts.
3. Check the current residual at every free node below 10 pA, total
   source imbalance below 100 pA and load power agreement within
   0.1 pW. The current sum includes both supply pins of each memory.
4. For **every** pin compare the independent loss against the change
   in its voltage between loaded and zero-control simulations. The
   threshold is 1.001 µV, allowing one microvolt from differencing two
   rounded voltages and one nanovolt of numerical precision. Check that
   omitting the explicit currents fails this comparison. In a separate
   typical-corner control, double the instance powers and require the
   independent worst, median, p99 and all six memory losses to double.
5. For each instance add the larger supply loss to its own ground rise.
   Report the largest such sum, the largest among instances with
   positive modeled load, the median, the 99th percentile and each SRAM.
   The maxima on different rails need not occur at the same cell.

## Replay a scene

Use the pinned PDK and Docker image described in the [implementation
guide](../README.md). Start from that guide's activity directory for
the tuned 2+2 peak or V10 matched peak, with the per-corner JSON and
the original OpenSTA logs. The solver used Python 3.12, NumPy 2.2.6
and SciPy 1.15.3, installed in the isolated experiment workspace.
The review of archived JSON uses only Python's standard library.

```sh
I=verification/implementation/activity
A="$O/power/matched-peak"
G="$O/grid"
python3 -IB "$I/grid.py" "$P" "$A" typ "$G/zero-typ" --factor 0
python3 -IB "$I/grid.py" "$P" "$A" typ "$G/matched-peak-typ"
python3 -IB "$I/grid.py" "$P" "$A" typ "$G/matched-peak-double" --factor 2
OPENBLAS_NUM_THREADS=1 python3 -IB "$I/grid_solve.py" "$A" "$G/matched-peak-typ"
OPENBLAS_NUM_THREADS=1 python3 -IB "$I/grid_solve.py" "$A" "$G/matched-peak-double"
```

Make one zero control for each layout and corner. Use the same control
within that layout and corner across all modes and both profiles. The
checked summaries retain deck, Tcl, CSV, model, solver, activity and ODB
hashes. A repeat of the actual electrical solve needs the uncompressed
database, tools, logs and decks. JSON alone checks consistency.
