# Power and memory access study

The SRAM output is registered. A protocol program spending a thousand clocks in a single delay needs the same word throughout that delay. V4d reads that word each clock. V5 retains the output and suppresses redundant reads. START and APPEND still access the SRAM. The retirement schedule stays unchanged.

## Comparison at 50 MHz

Each row covers 32,768 clock periods of an already initialized workload. The program and primary-pin stimulus are identical between revisions. Each row is a separate experiment. Values are **estimated total project-core power in mW** under the nominal 1.20 V, 25 °C library. They include clock activity and modeled leakage.

| Workload | V4d (mW) | V5 (mW) | Change |
|---|---:|---:|---:|
| Idle with a running clock | 1.048 | 1.063 | +1.5% |
| 4,096-clock programmable delay loop | 1.750 | 1.071 | -38.8% |
| Waiting for a host byte | 1.740 | 1.061 | -39.0% |
| UART transmitting A5 repeatedly | 1.750 | 1.076 | -38.5% |
| 5 MHz SPI sending A5 repeatedly | 1.814 | 1.573 | -13.3% |
| Two jumps alternating addresses | 1.780 | 1.797 | +1.0% |

Actual VCD switching activity from the mapped cells and memory pins was joined with the corresponding Liberty power tables and extracted nominal SPEF. Every reported activity pin was annotated. The model omits the shared shuttle multiplexer, package pads, external pull-ups, cables, FPGA power and board regulators. Zero-delay functional traces omit transient internal glitch activity. A different place-and-route result or workload can change these estimates. They are not silicon measurements and should not be added across rows.

For a direct hardware cross-check, a separate ACZ702 fixture observed the enable of an inferred Xilinx block RAM while two paired FPGA bitstreams ran 20 identical workloads each. There were 174,823 active instruction reads in V4d and 2,135 in V5 for that particular workload mix. The sampled pin traces and execution times matched. Counts measure memory accesses rather than joules.

The enable predicate adds a compare on the path to SRAM MEN. Slow-corner input setup slack at the enable fell from +12.391 ns to +8.644 ns. The complete V5 layout remained within the 20 ns clock period. Two upper-bound controls are visible in the table. A running clock still costs power in idle, and a program that changes address on every instruction cannot save fetches.

The [evidence file](evidence/power-v4d-v5.json) includes the netlist, SPEF, clock constraints, Liberty and program digests, workload durations, primary pin transitions, annotation counts and power components. [The runner](../verification/power/estimate.py) accepts the local physical-flow directory and an Icarus 13 binary directory. Its gate model asserts completion of reset and the expected starting and ending workload state. The [paired enable model](../experiments/sram_idle/activity.py) records the SRAM-access predicate separately.

## V6 lead candidate

The same six stimuli and 50 MHz clock on the V6 raw-plus-qualified reset layout yield 1.047 mW idle, 1.055 mW in the delay loop, 1.045 mW waiting for a queue, 1.060 mW for UART, 1.562 mW for 5 MHz SPI and 1.779 mW for alternating jumps. Each window again covers 32,768 clocks. [V6 evidence](evidence/power-v6.json) names the actual SPEF and netlist, and records every workload and annotation count. These are model estimates at nominal voltage and temperature. They do not measure energy consumed by a physical chip.
