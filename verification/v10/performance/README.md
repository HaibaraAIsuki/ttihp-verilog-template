# Four simultaneous SPI READs on ACZ702

```sh
python3 -IB verification/v10/performance/check.py
python3 -IB verification/v10/performance/check.py --simulate --reference /path/to/31c4024
```

The first command needs Python 3.10 or later and a C compiler. The second
also uses Icarus and the RV32I cross compiler to rerun the eight smoke
tests against the stored simulation reports and 4,096 decoded pin samples
for each build. Omit the reference argument to rerun V10 only. None of the
commands touches hardware.

## What was measured

A 50 MHz FPGA fixture feeds four synchronous mode 0 masters into the same
chip top used for synthesis. A group transfers four simultaneous one-byte
READs, each with 8 command clocks, 16 address clocks and 8 return clocks.
Each lane compares the internal result, physical IOBUF.O feedback and OE.
The reference ROM cannot drive the DUT. A sample one tick earlier tests
sensitivity to a 20 ns advance. A separate Pi 4 reads the monitor over
GPIO and records wall time. It does not generate the high-speed clocks.
See the [external host](../gpio) for independently clocked transfers.

| Build | RTL and firmware | Addresses on PPE0 through PPE3 |
| --- | --- | --- |
| pair | Released 31c4024 and optimized mixed loader | 128, 128, 4, 4 |
| matched | V10 and optimized four-engine loader | 128, 128, 4, 4 |
| full | V10 and the same four-engine loader | 128, 128, 128, 128 |

The checked-in [board.v](board.v) is the exact pair and matched fixture.
The full fixture changes only the generated address mask, as reproduced
by the checker. The [program builder](../../../programs/v10/build.py)
regenerates the two measured images using the fast and pair modes.
The first four addresses have identical values in the two programs.

The peak and reserve sets each contain 16 runs of 2^21 groups per build.
All groups include the gap and the delay waiting for the slowest lane.
The earlier start on the two standard lanes in pair keeps the four reply
windows overlapping. Under the faster V10 schedules the lead on lanes
0 and 1 decreases by 50 ticks for peak and 49 for reserve. The matched
and pair workloads keep the data order and phase offsets fixed. The
common runs replay the first 32 MiB with the *same* clock shapes, offsets
and lead on both builds. This distinguishes the effect of the new clock
budget from any change in output semantics.

## Evidence format and limits

In the [archive](../../../evidence/v10/performance), measurements.json
contains a record per recipe with name, 160-bit request, 320-byte FPGA
response and Pi counters (elapsed ns, final poll gap, snapshots and four
marker changes). The Pi read every response twice. Smoke rows append
the RTL response. Capture rows append the SHA-256 of each contiguous
65,536-byte block in pad.xz. Each block was read twice. simulation.xz
contains the smoke pin decode. The checker reconstructs the clocks,
counts, duty, address order, reference signatures and first errors. It
checks the full pad blocks, including intentional failures. Long runs
have counters and ordered signatures, without a saved byte-by-byte trace.

All 15 nonempty lane masks inject an error at group 13. At the deliberately
failing 6.25 MHz smoke point, all 128 groups fail in both RTL and hardware.
The hardware response differs from simulation at offsets 160–163 and 172.
All other report bytes and all per-lane error counts agree. The checker
requires that exact exception on each build. A run at a particular
phase and duty does not establish an unrestricted SPI rate, independent
clock margin or an ASIC electrical specification.
