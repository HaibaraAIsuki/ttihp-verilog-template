# Controller and loader comparison

```sh
python3 -IB verification/v10/software/test_images.py
python3 -IB verification/v10/software/compare.py /tmp/v10-schedule --reference /path/to/31c4024
```

Use a new folder. The reference checkout is optional. The comparison
generates the five [firmware variants](../../../programs/v10) and measures
the interval from the GO transfer until all four engines run. It excludes
the common 8,196 boot symbols. The CPU instruction fetch monitor uses a
named generate block in a temporary copy. The experimental CPU switches
apply only to those temporary builds. The selected case retains the
original parameter settings.

Each trial verifies every appended word and its destination, startup status,
one shared launch, and 128 groups of four reads at 6 low and 6 high clocks.
The CPU runs a scratch write/read loop during the 61,544 measured clocks.
The four CPU alternatives must preserve the ordered list of MMIO accesses
under the fast image. The mixed loader also has to take the same number of
cycles on the release and V10. The MMIO hash omits timestamps. The complete
timestamped records stay under the new folder.

Use [the measured counts](../../../evidence/v10/frontend/cycles.csv) to
separate loader costs from steady-state peripheral throughput. The instruction
column counts accepted instruction bus transfers, including prefetch.
The other column counts non-instruction transfers outside MMIO. Neither
column counts retired instructions. This test does not model a speculative CPU.
