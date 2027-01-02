# Matched synthesis experiments

The [table](../../evidence/v10/frontend/synthesis.csv) includes the hash of
each set of 11 Verilog files, the resulting mapped netlist hash, cell count,
register count and mapped cell area in µm². Six fixed SRAM instances are
excluded from the standard-cell counts. These measurements precede physical
optimization. Compare routed implementations separately.

```sh
# Check all source transformations. Use a second 31c4024 checkout for release.
python3 -IB experiments/v10/synthesis.py /tmp/v10-sources --reference /path/to/31c4024

# Replay the same TT mapping recipe on all 19 cases with the pinned PDK.
export PDK_ROOT=/path/to/ihp-sg13/versions/e73adb4045731ddec21634146d536380057f6a26
python3 -IB experiments/v10/synthesis.py /tmp/v10-map --reference /path/to/31c4024 \
    --synthesis /path/to/runs/wokwi/06-yosys-synthesis
```

Use a fresh output path and the trusted TT step directory. Docker must have
the [pinned image](../../verification/v10/netlist/capture.py) cached. The
container runs offline. Omit the reference argument to skip the release
case. Repeat `--variant NAME` for a subset. The mapping replay checks the
cell histogram against the mapped Verilog and independently sums the
standard-cell areas from the pinned typical Liberty file using decimal
arithmetic. It checks the exact SRAM types and quantities separately.

| Variant | Difference under evaluation |
| --- | --- |
| release | Unmodified 2+2 RTL at 31c4024 |
| corrected_pair, corrected_four | Use the corrected controller, original PPE address logic and reader-side fault masking |
| limit | Compute the inclusive execution limit while programming |
| parallel | Also compute SRAM address alternatives and stall tests in parallel |
| optimized_pair | Enable enhanced hardware only on PPE0 and PPE1 in the selected design |
| before_link | Remove the jump link protection alone, keeping the FENCE and fetch corrections |
| choice1 | Select target bit 1 from the three possible jump sources |
| choice2, choice4 | Select target bit 1 by ALU or store state, respectively |
| before_fence | Historical J3 controller with the jump link correction and the original FENCE and fetch behavior |
| fence_only | Add FENCE writeback suppression to J3 |
| other_guard | Test the registered PC and the branch-result bit in parallel before issuing a fetch |
| selected | Check bit 1 of the chosen next PC before issuing a fetch |
| predecode | Register address-region classification early |
| alu, compare, both | PicoRV32 two-cycle ALU, comparator or both |
| barrel | PicoRV32 barrel shifter |

## Reading the comparisons

Compare `selected` with `optimized_pair` to isolate the cost of two more
enhanced engines under the same controller and optimizations. Only the
`ENHANCED` expression differs. The matching baseline before the address
and masking optimizations is `corrected_pair` versus `corrected_four`.

The `before_fence`, `fence_only` and `selected` rows show successive
controller snapshots. All three contain 3,088 registers. Suppressing FENCE
writeback changed the mapped area by +43.6212 µm². Adding the selected
fetch protection changed it by +72.5382 µm². These differences include
changes to logic mapping across the design. The link alternatives each
retain both protections to keep the comparison consistent.

Only `selected` is the V10 hardware candidate. Some experimental patches
deliberately restore defects and belong in the temporary build directories
only. The [loader experiment](../../verification/v10/software) measures
controller cycles separately. The mapped areas give no timing, power
or functional guarantees for the other variants.
