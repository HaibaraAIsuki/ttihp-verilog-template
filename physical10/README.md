# V10 physical implementation

The GHX16 layout uses four enhanced engines, the existing tile outline
and a 50 MHz clock. Compare the [routed records](../evidence/v10/physical)
with the [front-end and FPGA measurements](../docs/V10.md). The
[comparison CSV](../evidence/v10/comparison.csv) gives all 354
differences, including separate rows for the firmware and delay model.
The implementation numbers below refer to the extracted project block.
There is no fabricated sample in this experiment.

## Routed results

| Quantity | Released 2+2 | V10 | Relative change |
| --- | ---: | ---: | ---: |
| Flip-flops | 3,056 | 3,088 | +1.05% |
| Active cell area, µm² | 487,405.90 | 491,949.16 | +0.93% |
| Mean row density, % | 56.259 | 56.784 | +0.93% |
| Peak regular window, % | 61.202 | 63.793 | +4.23% |
| Peak narrow window, % | 53.440 | 65.920 | +23.35% |
| Clock buffers and inverters | 501 | 504 | +0.60% |
| Delay cells | 3,365 | 3,484 | +3.54% |
| Signal nets | 40,202 | 40,439 | +0.59% |
| Protection diodes | 79 | 66 | -16.46% |
| Routed length, µm | 1,872,092.69 | 1,872,784.07 | +0.04% |
| Longest net, µm | 1,987.69 | 1,779.79 | -10.46% |
| Signal routing vias | 286,491 | 285,806 | -0.24% |
| Minimum setup at 50% duty, ns | 3.0892 | 3.0567 | -1.05% |
| Minimum hold at 50% duty, ns | 0.1319 | 0.1351 | +2.39% |
| Minimum setup over 45–55% duty, ns | 2.0892 | 2.0567 | -1.55% |
| Minimum hold over 45–55% duty, ns | 0.1319 | 0.1351 | +2.39% |
| Minimum reported pulse slack, ns | 8.3368 | 8.3702 | +0.40% |
| Minimum setup with R/C stress, ns | 1.9075 | 2.0014 | +4.92% |
| Minimum hold with R/C stress, ns | 0.1282 | 0.1313 | +2.37% |
| Minimum slew slack with R/C stress, ns | 0.1883 | 0.1297 | -31.11% |
| Minimum load slack with R/C stress, pF | 0.03884 | 0.04692 | +20.81% |

While the changes in each column use the release as denominator,
each slack is a margin in its own right. A larger positive slack gives
more room. V10's limiting swept setup is at 55% high time
in `nom_slow_1p08V_125C`, from `soc.ports.gate[1]` to `uio_oe[1]`.
The limiting hold check is at 50% in `nom_fast_1p32V_m40C`,
from `soc.mac_io.idle[4]` to `soc.mac_io.idle[7]`. See the
[33 operating points](../evidence/v10/physical/selected/duty) and the
[R/C stress results](../evidence/v10/physical/selected/cross-rc).
## What is held constant

The [2+2 reference](https://github.com/HaibaraAIsuki/ttihp-verilog-template/tree/31c4024ff537c6acdb2c0fb8d26d564d4a80f3fa)
and V10 use the same IHP CMOS5L 8 × 4 template, 1,724.16 × 710.64 µm,
four signal routing layers, 20 ns period and six SRAMs. Both use the
[recorded PDK, image, timing libraries and active constraints](../verification/implementation/duty/reference.json).
Only the scratch instance path and its two power hooks change in
[the configuration](../src/config.json). Both supply pins of each
memory connect to VPWR and the return connects to VGND.

| Macro | Organization | Origin in µm | DEF orientation |
| --- | --- | --- | --- |
| Program | 1,024 × 32 | 48.00, 35.88 | FS |
| Scratch | 512 × 32 | 554.40, 36.60 | FS |
| PPE0 | 256 × 16 | 1,080.16, 35.11 | FS |
| PPE1 | 256 × 16 | 1,428.16, 556.75 | N |
| PPE2 | 256 × 16 | 1,428.16, 35.11 | FS |
| PPE3 | 256 × 16 | 1,080.16, 556.75 | N |

The 332,411.008 µm² of memory rectangles are separate from the active
standard cells. Row area excludes blocked regions. The die area also
contains routing, power, whitespace and physical-only cells. The average
and moving-window densities use active cell area divided by available
row area. The [exact sweep](../verification/implementation/verify.py)
checks 100 × 100 µm windows. Where at least half of the window contains
legal rows the project ceiling is 80%. With some rows but less than
half it is 85%. These are engineering screens. Foundry metal-density
and spacing rules require the separate layout checks.

## Implementation changes

* The [project plugin](../librelane_plugin_ppe.py) and
  [isolation step](../isolate.tcl) break up concentrated loads, isolate
  SRAM inputs and handle tied reset pins and data-path hold repair.
  The [setup steps](setup.tcl) preserve the original clock budget.
  The 3.92 ns setup target used during global routing guides the
  optimizer. It does not alter the signoff period.
* [Placement](place1.tcl), [sizing](size1.tcl) and subsequent stages
  balance both data path polarities. The [hold plan](hold.json)
  contains 3,746 receiver entries. Repeated entries at a receiver
  specify a chain. [Clock sizing](clocksize.tcl) retains extra drive
  on the branches feeding falling-edge outputs.
* [The final repair](repair.tcl) checks the expected instance, master,
  terminal, net and site where applicable. The final sizing and
  routing choices depend on this placement and instance numbering.
  Antenna diodes can change the electrical count. Timing, slew, fanout
  and capacitance are checked again after actual detailed routing,
  antenna repair, fill insertion and extraction.
* All final candidates started from synthesis with no borrowed layout
  checkpoint. Placement experiments and pre-antenna estimates were used
  to select changes for new runs. The branch contains the plan needed for
  the selected implementation. Its exact [inputs](../evidence/v10/physical/selected/frozen.json)
  include the template, PDK and source digests. A modified design,
  different toolchain or changed instance numbering may invalidate these
  plan files.

## Electrical closure

JHX1 stopped at Project.Electrical. The clock driver
`clkbuf_6_6__f_clk_regs/X` drove six functional sinks and four diodes.
The standard-cell default maximum fanout of eight takes precedence over
the less restrictive design setting of ten. The fast load on
`wire19557/X` was 0.357489 pF and that on `_34321_/Y` was 0.358307 pF.
The 1× buffer and inverter were each rated for 0.300 pF.
The corresponding 2× cells are rated for 0.600 pF in the same
library. Capacitance must be checked against the actual driver at each
corner.

The [diagnostic archive](../evidence/v10/electrical) includes the old
failures and the replacement. JHX3 recovered the three JHX1 pins but
left a capacitance violation and twelve slow-corner slew violations.
KHX2 passed the preliminary extracted screen before antenna repair.
Four added diodes took wire15901/X from five loads to nine. KHX3
avoided that failure but place14996/X reached 0.343283 pF at fast.
No check was disabled. The [audit](../verification/implementation/electrical.py)
counts every reported pin and compares each failing set against the
original STA checks. The JHX and KHX layouts share the J3
RTL and incoming DEF. The GHX trials use the revised FENCE and instruction
target checks, a new incoming DEF and a new placement plan. The timing
libraries and active SDC are common to both generations. The
[profile](../verification/implementation/electrical_profiles.json)
identifies the source inputs. Pin names have meaning within a generation.

### Archived J3 drivers at the fast corner

| Driver | JHX1 sinks + diodes | KHX9 sinks + diodes | JHX1 load, pF | KHX9 load, pF | KHX9 limit, pF |
| --- | ---: | ---: | ---: | ---: | ---: |
| `clkbuf_6_6__f_clk_regs/X` | 6 + 4 | 6 + 0 | 0.18561 | 0.09946 | 2.400 |
| `wire19557/X` | 4 + 0 | 4 + 0 | 0.35749 | 0.36884 | 0.600 |
| `_34321_/Y` | 8 + 0 | 8 + 0 | 0.35831 | 0.12312 | 0.600 |
| `wire15901/X` | 5 + 0 | 3 + 0 | 0.19099 | 0.12814 | 0.600 |
| `place14996/X` | 7 + 0 | 7 + 0 | 0.13019 | 0.13022 | 0.600 |

### Selected GHX16 drivers at the fast corner

| G1 driver | Sinks + diodes | Fanout limit | Load, pF | Limit, pF | Slack, pF |
| --- | ---: | ---: | ---: | ---: | ---: |
| `clkbuf_6_4__f_clk_regs/X` | 6 + 0 | 8 | 0.23016 | 2.400 | 2.16984 |
| `wire15822/X` | 2 + 1 | 8 | 0.07805 | 0.600 | 0.52195 |
| `_39605_/Y` | 1 + 0 | 8 | 0.05868 | 0.600 | 0.54132 |
| `wire15645/X` | 4 + 0 | 8 | 0.28359 | 0.600 | 0.31641 |
| `wire19579/X` | 1 + 0 | 8 | 0.25345 | 0.600 | 0.34655 |
| `_52467_/Y` | 4 + 0 | 8 | 0.08683 | 0.600 | 0.51317 |
| `_48507_/Y` | 5 + 0 | 8 | 0.08492 | 0.600 | 0.51508 |
| `_48551_/X` | 6 + 0 | 8 | 0.17487 | 0.600 | 0.42513 |
| `wire15630/X` | 5 + 0 | 8 | 0.16453 | 0.600 | 0.43547 |
| `clkbuf_6_1__f_clk_regs/X` | 7 + 0 | 8 | 0.31487 | 2.400 | 2.08513 |
| `place13910/X` | 5 + 0 | 8 | 0.15062 | 0.600 | 0.44938 |
| `clkbuf_6_0__f_clk_regs/X` | 7 + 0 | 8 | 0.23590 | 2.400 | 2.16410 |
| `clkbuf_6_6__f_clk_regs/X` | 6 + 0 | 8 | 0.15437 | 2.400 | 2.24563 |
| `place15312/X` | 5 + 0 | 8 | 0.09969 | 0.600 | 0.50031 |

| Design | Diodes before detailed routing | Added after routing | Final |
| --- | ---: | ---: | ---: |
| 2+2 | 15 | 64 | 79 |
| JHX1 | 26 | 58 | 84 |
| V10 | 19 | 47 | 66 |

The [diode records](../evidence/v10/diodes) also track the functional
connections and placements before and after repair. The [final
checks](../evidence/v10/electrical/selected.json) report zero slew,
load and fanout failures at each of the three corners.

### Extracted trials

Each row represents a fresh run from synthesis. Counts are the
largest number of failing pins in any single library corner, separately
for each rule. The two timing columns are the worst reported slacks
across all three corners with a 50% clock. Trial slacks describe the
extracted design even when a separate electrical rule rejects it.
Each row links to its pin measurements.

| Layout | Diodes added | Final diodes | Fanout | Load | Slew | Setup, ns | Hold, ns |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [JHX1](../evidence/v10/electrical/jhx1.json) | 58 | 84 | 1 | 2 | 0 | 2.5425 | 0.1274 |
| [JHX2](../evidence/v10/electrical/jhx2.json) | 63 | 89 | 0 | 3 | 7 | 2.5270 | 0.1148 |
| [JHX3](../evidence/v10/electrical/jhx3.json) | 55 | 81 | 0 | 1 | 12 | 2.5773 | 0.1259 |
| [KHX1](../evidence/v10/electrical/khx1.json) | 62 | 88 | 1 | 2 | 6 | 2.9091 | 0.1149 |
| [KHX2](../evidence/v10/electrical/khx2.json) | 71 | 97 | 1 | 0 | 0 | 2.9280 | 0.1126 |
| [KHX3](../evidence/v10/electrical/khx3.json) | 56 | 82 | 0 | 1 | 0 | 2.9120 | 0.1142 |
| [KHX4](../evidence/v10/electrical/khx4.json) | 66 | 92 | 0 | 0 | 0 | 2.8929 | 0.1102 |
| [KHX5](../evidence/v10/electrical/khx5.json) | 78 | 104 | 1 | 0 | 0 | 3.0857 | 0.1082 |
| [KHX6](../evidence/v10/electrical/khx6.json) | 59 | 85 | 0 | 0 | 0 | 3.1166 | 0.0873 |
| [KHX7](../evidence/v10/electrical/khx7.json) | 65 | 91 | 1 | 0 | 0 | 3.1609 | 0.0677 |
| [KHX8](../evidence/v10/electrical/khx8.json) | 57 | 83 | 0 | 0 | 0 | 2.9681 | 0.1199 |
| [KHX9](../evidence/v10/electrical/khx9.json) | 67 | 93 | 0 | 0 | 0 | 3.1238 | 0.1209 |
| [KHX10](../evidence/v10/electrical/khx10.json) | 59 | 85 | 1 | 0 | 0 | 3.1400 | 0.1402 |
| [GHX1](../evidence/v10/electrical/ghx1.json) | 59 | 78 | 0 | 1 | 10 | 2.5550 | 0.1286 |
| [GHX2](../evidence/v10/electrical/ghx2.json) | 62 | 81 | 0 | 0 | 10 | 2.3066 | 0.1258 |
| [GHX4](../evidence/v10/electrical/ghx4.json) | 63 | 82 | 0 | 0 | 10 | 2.3184 | 0.1324 |
| [GHX6](../evidence/v10/electrical/ghx6.json) | 58 | 77 | 0 | 0 | 0 | 2.9499 | 0.1311 |
| [GHX7](../evidence/v10/electrical/ghx7.json) | 67 | 86 | 0 | 0 | 0 | 2.8103 | 0.1313 |
| [GHX8](../evidence/v10/electrical/ghx8.json) | 60 | 79 | 2 | 0 | 0 | 2.8187 | 0.1358 |
| [GHX11](../evidence/v10/electrical/ghx11.json) | 65 | 84 | 0 | 0 | 0 | 2.9966 | 0.1441 |
| [GHX13](../evidence/v10/electrical/ghx13.json) | 48 | 67 | 0 | 0 | 0 | 2.9952 | 0.1377 |
| [GHX14](../evidence/v10/electrical/ghx14.json) | 58 | 77 | 0 | 0 | 0 | 2.9869 | 0.1334 |
| [GHX15](../evidence/v10/electrical/ghx15.json) | 68 | 87 | 0 | 0 | 0 | 2.8569 | 0.1425 |
| [GHX16 (selected)](../evidence/v10/electrical/selected.json) | 47 | 66 | 0 | 0 | 0 | 3.0567 | 0.1351 |
| [GHX17](../evidence/v10/electrical/ghx17.json) | 64 | 83 | 0 | 0 | 0 | 3.0414 | 0.0784 |

In the J3 series, KHX4 was the first trial with all three failure counts at zero.
KHX5 improved setup, but six protection diodes took a six-load NAND
output to twelve loads. The selection screen required zero violations,
at least 3 ns of setup and 100 ps of hold at 50% duty, and the duty and
extraction checks described below. These engineering goals were applied
to the final extracted layouts under the existing clock constraints.

## Interpreting the margins

The nominal results refer to a 50% high time. The duty study covers
45–55% high time at a fixed 20 ns period, with separate runs at all
three library corners. The project evaluates 2 ns setup and 80 ps
hold floors over this sweep. A second screen varies extracted resistance
and capacitance independently by ±5% at the duty extremes. This is a
sensitivity experiment. The PDK extraction and Liberty coverage limit
what the results imply about silicon. Pulse tests are limited to those
present in the libraries. The SRAM models lack a low pulse check here.
No frequency above 50 MHz is being specified.

Use [the full reproduction guide](../verification/implementation/README.md)
to compare a downloaded GDS run, including the Tiny Tapeout precheck,
gate simulation, propagation screen, static grid study and reset checks.
The standard full-flow DRC switches remain as in the released configuration.
The separate Tiny Tapeout precheck runs the IHP KLayout deck. A clean
router report alone cannot establish that result.

### Data and output enable at release

For a leased push-pull pin held high before release, the RTL change
separates the earliest falling data launch from the falling enable
launch by one reference clock. Compare the two routed delays from
the actual registers on each of eight UIO pins. Positive separation
means that the modeled enable falls first.

| Layout | Nominal extraction minimum, ns | Minimum with R/C trials, ns | Conservative cross-view gap, ns | Windows with a negative lower bound |
| --- | ---: | ---: | ---: | ---: |
| [2+2](../evidence/v10/physical/release/turnoff/turnoff.csv) | -0.3830 | -0.3900 | -1.5546 | 456 / 456 |
| [V10](../evidence/v10/physical/selected/turnoff/turnoff.csv) | 19.5784 | 19.5720 | 18.3452 | 0 / 456 |

The [falling-path comparison](../verification/implementation/README.md#high-data-through-a-normal-release)
uses 57 views per chip. A negative lower bound allows overlapping
arrival ranges without proving a physical glitch. The cross-view
column combines different operating points for each pin. This
comparison applies at the project boundary during normal operation.
A changing lease, guard, stream, open drain, reset and external
pad or board delay require separate analysis.

## Energy and activity

The first two rows hold the older 118-word program and timing fixed.
The remaining rows compare the tuned 205-word control with the four
enhanced targets serving the same requests at 5/4 and 6/4. Each profile
has 128 parallel groups returning 512 bytes. The core runs at 50 MHz.
All values here are typical-corner estimates. Both delay models use
extracted loading. Only the inertial replay adds propagation when
generating the switching activity.

| Program and rate | CPU after FIRE | Activity | 2+2 mW | V10 mW | Change | 2+2 nJ/B | V10 nJ/B |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| Original peak | Scratch | Zero delay | 14.2128 | 14.1949 | -0.13% | 30.1667 | 30.1286 |
| Original reserve | Scratch | Zero delay | 14.1856 | 14.1703 | -0.11% | 32.3787 | 32.3436 |
| Matched peak | Scratch | Zero delay | 14.2950 | 13.5686 | -5.08% | 25.7667 | 24.4573 |
| Matched reserve | Scratch | Zero delay | 14.2582 | 13.4642 | -5.57% | 27.9816 | 26.4234 |
| Matched peak | Scratch | Inertial | 14.5150 | 13.7942 | -4.97% | 26.1633 | 24.8640 |
| Matched reserve | Scratch | Inertial | 14.4686 | 13.6792 | -5.46% | 28.3946 | 26.8453 |
| Matched peak | Wait | Zero delay | 13.4132 | 12.6448 | -5.73% | 24.1772 | 22.7922 |
| Matched reserve | Wait | Zero delay | 13.3757 | 12.5402 | -6.25% | 26.2498 | 24.6102 |
| Matched peak | Wait | Inertial | 13.5850 | 12.8069 | -5.73% | 24.4870 | 23.0844 |
| Matched reserve | Wait | Inertial | 13.5381 | 12.6915 | -6.25% | 26.5685 | 24.9071 |

The wait program replaces background RAM traffic with eight iterative
shifts into x0 and a jump. The CPU and clock tree remain active. It
sacrifices the scratch memory self-test. These results apply to this
program, gap and payload mix. The expanded case uses all four tables.
The board timing experiments and service power vectors use different
group lengths. Use each power window's own cycle count for nJ per byte.

| V10 workload | CPU | Zero delay, mW | Inertial, mW | Model shift | Inertial nJ/B |
| --- | --- | ---: | ---: | ---: | ---: |
| Matched peak | Scratch | 13.5686 | 13.7942 | +1.66% | 24.8640 |
| Matched peak | Wait | 12.6448 | 12.8069 | +1.28% | 23.0844 |
| Matched reserve | Scratch | 13.4642 | 13.6792 | +1.60% | 26.8453 |
| Matched reserve | Wait | 12.5402 | 12.6915 | +1.21% | 24.9071 |
| Expanded peak | Scratch | 13.5750 | 13.8010 | +1.66% | 24.8763 |
| Expanded peak | Wait | 12.6513 | 12.8137 | +1.28% | 23.0967 |
| Expanded reserve | Scratch | 13.4703 | 13.6856 | +1.60% | 26.8580 |
| Expanded reserve | Wait | 12.5463 | 12.6980 | +1.21% | 24.9198 |

| V10 workload | Wait vs scratch, zero delay | Wait vs scratch, inertial |
| --- | ---: | ---: |
| Matched peak | -6.81% | -7.16% |
| Matched reserve | -6.86% | -7.22% |
| Expanded peak | -6.80% | -7.15% |
| Expanded reserve | -6.86% | -7.22% |

Treat differences comparable to the model shift with care. The
[accounting procedure](../verification/implementation/README.md#checking-reported-power)
recomputes the totals from all reported instances and reconciles the
DEF count. The models exclude the external pad ring, board, regulators,
external pull-ups and unmodeled internal switching. No board current
was used to calibrate these power numbers.

### Six memory macros

The typical zero-delay activity records include the same 128 command
groups. The peak and reserve windows last 46,144 and 50,240 clocks.
Each read count is for **one** engine in the named pair. Scratch counts
include both reads and writes. The wait program keeps the per-clock
PPE access sequence unchanged. The last two engines on 2+2 serve four
addresses from ordinary program code. V10 uses table reads to serve
the same addresses.

| Service | Controller | Program reads | Scratch accesses | PPE0 or 1 reads | PPE2 or 3 reads on 2+2 | PPE2 or 3 reads on V10 | Change |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Peak | Scratch | 9,228 | 2,308 | 17,280 | 39,872 | 17,280 | -56.66% |
| Peak | Wait | 3,580 | 0 | 17,280 | 39,872 | 17,280 | -56.66% |
| Reserve | Scratch | 10,048 | 2,512 | 17,280 | 44,096 | 17,280 | -60.81% |
| Reserve | Wait | 3,898 | 0 | 17,280 | 44,096 | 17,280 | -60.81% |

Differences below are V10 minus the tuned 205-word control. The final
column combines all three sets of instances. These numbers use the power
tool's per-instance estimates. Only the underlying access events were
counted directly. The totals are rounded separately.

| Service | Controller | PPE2 + PPE3 SRAM mW, 2+2 | Same pair, V10 | Difference mW | Other four SRAMs Δ mW | All other instances Δ mW | Total Δ mW |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Peak | Scratch | 1.23199 | 0.55203 | -0.67996 | -0.00012 | -0.04635 | -0.72643 |
| Peak | Wait | 1.23178 | 0.55182 | -0.67996 | -0.00003 | -0.08839 | -0.76838 |
| Reserve | Scratch | 1.25091 | 0.50949 | -0.74142 | -0.00013 | -0.05245 | -0.79400 |
| Reserve | Wait | 1.25070 | 0.50928 | -0.74142 | -0.00003 | -0.09406 | -0.83551 |

See [the memory audit](../verification/implementation/activity/RAM.md)
for the independent trace comparison and [archived accesses](../evidence/v10/ram)
for all program and address-range controls.

### Launch interval

| Controller and image | GO to FIRE, clocks | Typical mW | Typical µJ |
| --- | ---: | ---: | ---: |
| 2+2 original | 9,294 | 12.1752 | 2.2631 |
| V10 compatible | 9,294 | 12.2160 | 2.2707 |
| 2+2 tuned | 10,744 | 12.1759 | 2.6164 |
| V10 four enhanced | 9,917 | 12.1530 | 2.4104 |

These windows exclude upload, the peer setup interval and traffic after
launch. They do not represent energy from power-up to the first response.

## Static rail loss and reset checks

| Layout | Normal operating points | Largest modeled rail loss, mV | Case | Static reset drivers | Tied sinks | Minimum sampled high Q / VDD |
| --- | ---: | ---: | --- | ---: | ---: | ---: |
| 2+2 | 18 | 0.74189 | `release-reserve-fast` | 1,216 | 3,054 | 0.9999487 |
| V10 | 36 | 0.81032 | `reprogrammed-reserve-fast` | 1,303 | 3,086 | 0.9999398 |

The [DC study](../verification/implementation/activity/GRID.md)
uses program-dependent average currents and the specified on-block
source assumptions. The doubled-load control is excluded above.
Dynamic droop, package impedance, ageing and electromigration lifetime
are outside this study. The [reset runs](../verification/implementation/reset)
cover all static reset driver nets at the specified slow condition with
nominal extraction, plus separate stress cases. The two asynchronous
release stages have separate timing checks.

The [verification record](../docs/V10-verification.md) relates the
netlist to the RTL, reachable program state and public observations.
The owner requested the four-enhanced experiment. AI implemented the
changes and ran the tools. Independent human review of the candidate,
its assumptions and the evidence is pending.
