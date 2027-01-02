# Replaying the power summary

Use the signed sum of the complete instance table for power and energy on
both layouts. The [estimator](estimate.py) computes each sum with
`math.fsum`. It preserves the two original OpenSTA summaries, the instance
count, hashes of the names and table, and all four independently summed
columns. The [checker](accounting.py) runs before and after VCD annotation.

## Two numerical regressions

These examples are in mW at the typical corner. KHX9 predates the final
controller changes and serves only as a numerical test case.

| Case and column | Printed Total | Sum of groups | Sum of instances |
| --- | ---: | ---: | ---: |
| [2+2 tuned reserve](../../../evidence/v10/physical/release/activity/strong-reserve-typ.json), total | 14.25825620 | 14.25815582 | 14.25815177 |
| KHX9 matched peak with wait loop, internal | 10.37798540 | 10.37813010 | 10.37814607 |
| KHX9 matched peak with wait loop, total | 12.62732780 | 12.62746830 | 12.62748306 |

The initial 2+2 run stopped on a 100.38 nW discrepancy between two printed
summaries. In the KHX9 run, the printed internal power fell 160.67 nW
below the sum of 87,959 instances. The difference of 15.482 ppm exceeded
the 2⁻¹⁶ relative screening limit. The corresponding sum of groups agreed
with the instance sum to 1.540 ppm. All 123,534 pins were annotated.
The SHA-256 of the post-annotation KHX9 instance table is
`dd63057d80953adaae4d8140b28801c1cd4b41e30172e5efac81289b48104bab`.

## Reconstructing the printed values

The following arithmetic reproduced all 344 printed fields from 43 local
STA logs with complete tables. This finding applies to the pinned tool,
flat netlists and report formats used here.

1. Read the ten significant digits in each instance field. Convert the
   internal, switching and leakage values to IEEE binary32. Keep negative
   diode contributions.
2. Sort instances lexicographically by name after removing Verilog
   escaping. Check that each name is still unique. OpenSTA lists the
   rows in power order, so adding them in display order changes the result.
3. Accumulate each of the three components separately in the name order,
   rounding to binary32 after every addition. Add the three results in
   column order with the same rounding.
4. Format the four results with eight digits after the decimal point in
   scientific notation. Require exact agreement with every printed
   `Total` field in both reports. A difference in the last printed digit
   fails this check.

The independent sum of groups must still agree with the signed instance
sums to 2⁻¹⁶ relative for internal, switching and total power and 2⁻¹⁰
for leakage. Each row still has the 2⁻²² arithmetic check. When the
grand total exceeds a screening limit, the archive includes the four
independently reconstructed values in `binary32_W`. Archive review
checks their precision, sum and exact agreement with the saved report.
Existing records within the screening limits keep their original format.
Rechecking all instance values requires the raw STA log.

An additional plausibility check on the saved reconstruction uses the
standard sequential rounding bound. For each component, let `n` be the
number of instances, `u = 2⁻²⁴` and `v = (n + 1)u`. Require `v < 1`.
At capture the sum of absolute inputs must be at most twice the signed
sum. With the normal binary32 magnitudes in these runs, the input
conversion and additions give a relative error bound of `2v/(1 − v)`.
The checker uses that bound to reject a mis-scaled replay even if its
printed numbers were changed together. Exact reconstruction and the
group checks remain mandatory. This procedure verifies numerical
accounting only. It changes no physical constraints or power model.

## Reproduce

Run `python3 -IB verification/implementation/activity/test_accounting.py -v`
from the checkout. The synthetic regression uses independent C float
results for two different instance orders. It checks that the energy
estimate stays constant and that a swapped order, a changed digit,
a missing reconstruction, a wrong scale or a corrupted group fails.

For a raw log produced by the estimator, set `POWER_LOG` to its path and
run the following in the same environment used for power capture.

```sh
python3 -IB - "$POWER_LOG" <<'PY'
from pathlib import Path
import runpy
import sys
estimate = runpy.run_path('verification/implementation/activity/estimate.py')
parse = estimate['parse']
pins, groups, audit = parse(Path(sys.argv[1]).read_text())
print(pins, 'annotated pins', audit[1]['count'], 'instances')
print(audit[1]['sum_W'][3]*1000, 'mW')
PY
```
