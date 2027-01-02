# Evidence from the implemented chip

Start at the [physical comparison](../../physical10/README.md). The scripts
below separate checks on archived records from the experiments that produce
them. All commands run from the project root with assertions enabled.

## Check the records

Python 3.12 and the files in this branch are sufficient for this part.

```sh
I=verification/implementation
python3 -IB "$I/review.py" --release
python3 -IB "$I/supplement.py" --release
python3 -IB "$I/review.py"
python3 -IB "$I/supplement.py"
```

The [two evidence folders](../../evidence/v10/physical) preserve the
per-corner and per-port results. The checks reconcile the counts and
minima, endpoint classes, floorplan and macro geometry, moving-window
density, routing and connectivity, and the screened activity, reset and
propagation summaries. The V10 review also binds the source files and the
Tiny Tapeout precheck inputs. These commands read archived results. Only
fresh EDA runs exercise the implementation tools again.

The [second elaboration](frontend/README.md) checks the production word
operators before mapping. The full run uses the exact production capture
and compares two frontend readings of all eleven RTL source files.

## Verify a new artifact

Set `P` to the root of the archived project containing `runs/wokwi`. The
[workflow](../../.github/workflows/gds.yaml) uses the Tiny Tapeout IHP
template. For a hosted ZIP extracted directly into a different directory,
point `F` at the folder containing `metrics.json`, `gds`, `def`, `nl`,
`spef`, `sdf` and the other final views.

```sh
I=verification/implementation
F="$P/runs/wokwi/final"
python3 -IB "$I/layout.py" "$F"
```

Use `--release` with the preserved 2+2 artifact. The comparison normalizes
only the timestamps described in [layout.py](layout.py). It checks the
outcome metrics and ten physical and logical views. For exact file
identity compare raw hashes in `original.json` as well. A changed DEF,
netlist or SPEF requires a new analysis. A different GDS needs separate
attention even if the timing views agree.

### GitHub Actions identity check

Run this check on a clean checkout of the V10 commit. Use the run IDs for
the branch push. Download the API records and ZIP files directly from
GitHub using the GitHub CLI. Keep the records together with the archives
until the audit is complete. Set `repo` to the owner's repository and
`G`, `T` and `D` to the numeric gds, test and docs run IDs respectively.
Use an empty directory `O` outside the checkout. The API responses and
the local checkout are trusted inputs.

```sh
set -e
for id in "$G" "$T" "$D"; do
  dir="$O/$id"
  mkdir -p "$dir"
  url="repos/$repo/actions/runs/$id"
  gh api "$url" > "$dir/run.json"
  gh api "$url/jobs" > "$dir/jobs.json"
  gh api "$url/artifacts" > "$dir/artifacts.json"
  for pair in $(python3 -c 'import json,sys
for a in json.load(open(sys.argv[1]))["artifacts"]:
    if a["name"] in {"tt_submission","GDS_logs","precheck_reports","gatelevel_test_results","test-results"}:
        print(str(a["id"])+"/"+a["name"])' "$dir/artifacts.json"); do
    gh api "repos/$repo/actions/artifacts/${pair%/*}/zip" > "$dir/${pair#*/}.zip"
  done
done
python3 -IB verification/implementation/hosted.py "$O/$G" "$O/verified" --test "$O/$T" --docs "$O/$D"
```

[The checker](hosted.py) binds each workflow, job, source and ZIP digest
to one branch and SHA. It validates both embedded commit IDs, the
PDK version, the submitted GDS, netlist, LEF and SPEF, the ten prechecks,
and each RTL and gate test by name. It also runs the ten-view comparison
and records raw file hashes in `verified/hosted.json`. The viewer job is
intentionally skipped on this branch. Keep the downloaded GDS with the
verified record. The local GDS can have different library and structure
timestamps. Use `--release /path/to/31c4024` for the earlier
`jane-street-v1` tag run with the old test list. Its docs run is optional.

## From RTL to the routed gates

[The logic audit](logic.py) links the word-level refinement, arbitrary
initial-state proof, state-domain induction, three Boolean equivalence
checks, post-route four-state comparison and local gate simulations.
It checks the input hashes and source version in the capture, the initial
and step counts, the state-domain covers and the injected faults.
[The netlist guide](../v10/netlist/README.md) lists the trust boundaries.
A record check does not rerun a solver.

```sh
python3 -IB verification/implementation/logic.py
python3 -IB verification/initial/review.py --replay
```

For a complete rerun, let `N` be fresh [netlist replay](../v10/netlist)
output. Let `RTL` be the output of [the formal and edge
suite](../v10/README.md), and `P` the unmodified implementation workspace.
Run these commands from a clean project checkout with the TT PDK,
RISC-V tools, Icarus and cocotb on the configured test paths. All paths
in this example are absolute. Set `O` to an empty scratch directory.

```sh
set -e
run="$P/runs/wokwi"
for stage in rtl mapped routed; do
    dir="$O/$stage"
    mkdir -p "$dir"
    git archive HEAD test programs/v10 src sdk | tar -xf - -C "$dir"
    if [ "$stage" = rtl ]; then
        (cd "$dir/test" && COCOTB_RANDOM_SEED=100403 make -B)
    else
        if [ "$stage" = mapped ]; then
            cp "$run"/06-yosys-synthesis/*.nl.v "$dir/test/gate_level_netlist.v"
        else
            cp "$run"/final/nl/*.nl.v "$dir/test/gate_level_netlist.v"
        fi
        (cd "$dir/test" && COCOTB_RANDOM_SEED=100402 make -B GATES=yes)
        bash verification/v10/edges/run.sh "$PWD" "$dir/edges" \
          "$dir/test/gate_level_netlist.v" "$PDK_ROOT/ihp-sg13cmos5l"
    fi
    python3 -m cocotb_tools.check_results "$dir/test/results.xml"
done
python3 -IB verification/implementation/logic.py --capture \
  "$N" "$O/rtl" "$RTL" "$O/mapped" "$O/routed" --output "$O/gates.json"
```

The capture checks the raw solver logs before accepting the compact
record. Each of the eleven public tests must execute on all three
representations and take the same simulated time. The directed edge
traces compare 48 table observations and 16 drive or release events,
the boot images and the final public mailbox result. RTL-only mailbox
diagnostic wires are outside the gate comparison. For arbitrary old
contents, see [the state-set replay](../initial/README.md). For path
delays, use [the pin screen](../propagation/README.md).

## Geometry and timing

Use a fresh output path `O` outside the project being tested. The full
flow directory includes the merged configuration and stage recordings.
Set `PDK_ROOT` to the **version directory** containing
`ihp-sg13cmos5l`. [The technology description](duty/reference.json) pins
the PDK, Docker image, timing models and active SDC. The sweeps validate the
library and constraint digests before running the extracted model.

```sh
mkdir -p "$O"
python3 -IB "$I/verify.py" "$F"/def/*.def --out "$O/density"
python3 -IB "$I/connectivity.py" "$F"/def/*.def >"$O/connectivity.json"
python3 -IB "$I/routes.py" "$F" "$O/routing"
python3 -IB "$I/material.py" "$F" "$O/gds"
python3 -IB "$I/duty/sweep.py" "$P" --out "$O/duty"
python3 -IB "$I/duty/sweep.py" "$P" --out "$O/duty" --parse
python3 -IB "$I/duty/sensitivity.py" "$P" "$O/sensitivity"
python3 -IB "$I/duty/cross_rc.py" "$P" "$O/cross-rc"
python3 -IB "$I/ports.py" "$P" "$O/ports"
```

* The DEF density audit counts placed active cells against legal row
  area. The [GDS audit](material.py) requires KLayout Python bindings.
  It cross-checks placement and pins, and samples drawing-layer coverage
  including rail, cell and macro geometry. Keep the official DRC, LVS,
  antenna and precheck verdicts with these diagnostic measurements.
* At 20 ns, sweep the high fraction from 45 through 55 percent in
  one-point increments across fast, typical and slow libraries. Reconcile
  50 percent with the flow. Include both clock polarities and mixed-edge
  paths, SRAM and public I/O endpoints and reset recovery and removal.
  The scripts also screen high and low pulse checks actually present
  in the libraries. The models expose no low-pulse SRAM checks or
  independent minimum-period checks here.
* The port audit follows 18 inputs, 24 outputs and 17 synchronization
  paths at both check types, three duties and three corners. It does
  not characterize metastability.
* The R/C sensitivity sweep includes the original extraction and
  joint 1, 2 and 5 percent increases at the two duty extremes in the
  slow library. A second table crosses ±5 percent resistance and
  capacitance independently, at both extremes and all three corners.
  Its 30 records include six nominal controls. The scaled extractions
  are engineering stress tests. They do not characterize foundry variation.

### Tracking antenna repair

The [electrical audit](electrical.py) uses the pre-existing three Liberty
corners and unchanged SDC. It compares all reported pins with each
original failure set. To repeat this step, point `P` at a complete
LibreLane project with the corresponding PDK available and use fresh
output paths.

```sh
python3 -IB "$I/electrical.py" --extract "$P" /tmp/v10-electrical
python3 -IB "$I/diodes.py" --record "$P" --out /tmp/v10-diodes.json
python3 -IB "$I/diodes.py"
python3 -IB "$I/electrical.py"
```

The [input profiles](electrical_profiles.json) separate the older
J3 experiments (JHX and KHX) from G1 (GHX). G1 includes the FENCE
writeback and misaligned instruction request fixes. Remapping changes
instance names, so each generation has its own probe set and physical
input hashes. The extractor verifies the full rule counts and every
failed pin in each corner, including unprobed drivers. Old failures
remain bound to the original extractor. The selected implementation is
also checked against the current RTL and physical files.

The [diode accounting](diodes.py) compares stages 47, 49 and 58. It checks
that the detailed router preserves all original cell kinds, coordinates,
drivers and signal connections. The subsequent stages can add antenna,
decap and filler cells. Every additional signal terminal must be the
input of a protection diode. The [archived rows](../../evidence/v10/diodes)
list the net, functional load count, initial diode count and final diode
count for each protected net and each probed driver. A count of added
diodes alone cannot determine fanout. For example, in JHX1 the affected
clock branch starts with six functional receivers and ends with four
diodes as well. Its fanout is ten. In KHX2, five functional loads and
four new diodes give nine. The per-corner OpenSTA reports independently
identify the same overloaded nets. The limit for these drivers is eight.

## High data through a normal release

In the [router](../../src/router.v), consider a push-pull output that
was driving high and is then disabled. Keep the lease and mapping
unchanged, with reset inactive and guard, stream, restart and deselection
absent. The previous design could clear data and enable on the same
falling edge. The V10 register keeps high data on that edge. The next
falling edge is the earliest possible normal transition to low.

[The timing check](turnoff.py) names the 16 output and enable registers
from the routed netlist and checks their identities against the
independent per-output timing reports. For each bit, it follows the
propagated clock to those two registers and requests both min and max
fall paths to the associated block ports. A generic hold query could
choose a different origin such as the running flag. The startpoint,
launch edge, Q transition, output transition, arrival and slack status
are checked separately for each report.

Subtract the latest falling enable arrival from the earliest falling
data arrival, with both times relative to their launch edge. In V10 add
one 20 ns period. A negative result means these timing bounds do not
establish enable-first ordering. It does not demonstrate a glitch.
A positive result is a modeled separation at the **block ports**.
Pad turn-off time, board loading, disturbances to the clock, lease
changes, open drain and asynchronous overrides are outside this test.
The model assumes the register and lease behavior checked by the RTL
and functional tests. It does not detect short internal hazards.

Each design has 33 nominal extraction views and another 24 with R and C
separately multiplied by 0.95 or 1.05 at the two duty extremes. That
gives 456 windows and 1,824 individual path checks. The additional
cross-view calculation combines the lowest data delay and highest OE
delay of the same pin across different operating points. This loose
bound is a sensitivity check. It need not describe a realizable chip
corner. Relative percentages for signed intervals are left blank in
the comparison CSV.

Set `P` to the root of a local hardening run, including the intermediate
OpenROAD stages, and `PDK_ROOT` as for the duty sweep. Use the same
arguments with `--release` for 2+2 and fresh output directories.

```sh
python3 -IB verification/implementation/turnoff.py --capture "$P" /tmp/v10-off
python3 -IB verification/implementation/turnoff.py
python3 -IB verification/implementation/turnoff.py --release
```

## Gate activity and energy

Set `REF` to a 31c4024 release checkout. Use `P` for the correct layout
for each tier. These commands illustrate the most demanding comparison
with equal transfers, identical clock ratios and identical addresses. Run
both profiles. The gate simulation, Icarus, RISC-V tools, Docker image
and versioned PDK must be available. Use a scratch directory
only if there is space for the uncompressed per-net VCDs.

```sh
for s in peak reserve; do
  python3 -IB "$I/activity/workload.py" "$O/traces/matched-$s" matched "$s"
  python3 -IB "$I/activity/estimate.py" "$P" "$O/traces/matched-$s" "$O/power/matched-$s" --side typ --side slow --side fast
done
```

| Mode | Layout | Boot image | Timing | Payload domains |
| --- | --- | --- | --- | --- |
| release | 2+2 | 118-word ordinary control | Original mixed | 128/128/4/4 |
| strong | 2+2 | 205-word ordinary control | All equal | 128/128/4/4 |
| compatible | V10 | 118-word ordinary control | Original mixed | 128/128/4/4 |
| reprogrammed | V10 | Four enhanced | Original mixed | 128/128/4/4 |
| matched | V10 | Four enhanced | All equal | 128/128/4/4 |
| expanded | V10 | Four enhanced | All equal | 128/128/128/128 |

Pass `--reference "$REF"` to `workload.py` for both 2+2 modes. For each
mode and profile, verify 128 four-channel groups, 512 return bytes,
4,096 sample points and the complete public output trace. Start the
strong and matched activity windows 183 clocks after their respective
FIRE events. The VCD covers the active interval only. Replay both sides
of the 128-entry table and the ordinary engines' four constants. The
power estimate uses gate transitions, extracted loading and the per-corner
library models at 50 MHz. The fixed inter-frame gap, phase pattern and
active CPU loop belong to this experiment. Recompute energy from this
workload's clock count. The [board runs](../../experiments/v10/control)
use different gaps and durations. Zero-delay switching misses glitch
power. The models do not include a physical I/O ring, package, external
pull-ups, regulator losses or unmodeled internal macro behavior.

### Inspecting all recorded pin values

Run `python3 -IB verification/implementation/activity/pins.py` to decode
[the service vectors](../../evidence/v10/propagation/service.hex.xz) using
the three activity records per case. To regenerate the archive, append
`--record "$O/traces" "$O/wait8"` after generating all six service modes
and the three eight-shift wait controls, with both profiles in each.
The archive is a concatenation of the original line-oriented vectors
in the order used by [the checker](activity/pins.py). Each record is
one live bit and five hex bytes in order UI, UIO input, UO, UIO data
and UIO direction. The audit verifies the full input, boot, response and
vector hashes independently. See the [observed release behavior](../../docs/V10-verification.md#data-and-direction-after-read)
for the differences between programs and control builds.

The [memory audit](activity/RAM.md) checks six SRAMs on each rising
edge of the same windows. It compares the VCD activity to RTL accesses
and reconciles their power at three corners.

### Checking reported power

The first typical-corner reserve run with the tuned 2+2 image stopped at
a fixed 100 nW cross-check. The reported total was 14.25825620 mW and the
sum of the five group totals was 14.25815582 mW, a 100.38 nW difference.
Rounding only the printed last digits cannot explain that residual.

For both layouts, the [estimator](activity/estimate.py) now requests
the complete instance table before and after VCD annotation. It checks
uniqueness, completeness, signs in the sums and the arithmetic of every
row. Use the accurately accumulated sum of the instance totals for the
power and energy figures. The tuned reserve example sums to 14.25815177 mW
across 86,888 instances, within 4.1 nW of the grouped value. Both original
summary tables, both independent sums and the table and instance-name
hashes are retained. The review checks the count against the DEF.

[Accounting](activity/accounting.py) checks each printed row to 2⁻²²
of the sum of the magnitudes of its components. It compares both the
grand total and sum of groups independently to the instance sums for
each column. The numerical screening limits are 2⁻¹⁶ relative for
internal, switching and total power and 2⁻¹⁰ for leakage. Leakage is
a small sum of many tiny contributions. The grouped comparison always
uses these thresholds. A grand total outside them must match a
[bit-for-bit reconstruction](activity/ACCOUNTING.md) of the tool's
single-precision reduction. The independent sum remains the reported
power value. These thresholds are local
consistency tests for the tool output. They give no physical accuracy
guarantee and have no effect on electrical or timing checks. Run
`python3 -IB verification/implementation/activity/test_accounting.py`
for the original discrepancy and deliberate corruptions.

### Isolate the effect of the CPU loop

All six ordinary benchmark modes retain the background RAM test. The
optional wait program changes the success path after the trigger. Compare
the two CPU loops at the same corner and on the same layout. Use strong
with the release and matched or expanded with V10. Reuse each mode and
profile's original workload folder, including its compiled RTL model.

```sh
for mode in matched expanded; do
  for profile in peak reserve; do
    k="$mode-$profile"
    python3 -IB "$I/activity/workload.py" "$O/normal/$k" "$mode" "$profile"
    python3 -IB "$I/activity/idle.py" "$O/normal/$k" "$O/wait/$k" 8
    python3 -IB "$I/activity/estimate.py" "$P" "$O/wait/$k" "$O/wait-power/$k" --side typ --side slow --side fast
  done
done
python3 -IB "$I/activity/wait_review.py" --release
python3 -IB "$I/activity/wait_review.py"
```

On the reference use `--reference "$REF"` in the workload command.
Run the strong peak case at the typical corner with 0, 1 and 8 shifts
and a jump. The estimates were 13.778, 13.734 and 13.413 mW in that
order. Keep eight shifts for the remaining comparisons. The full set
contains eight records for 2+2 and twelve for V10. The control's
14.295 mW typical peak estimate falls by 0.882 mW when it stops testing
the RAM. The combination logic accounts for about 0.436 mW and the
memories about 0.367 mW of that reduction. Clock-tree power stays
approximately 2.750 mW.

[The builder](activity/idle.py) checks that every public sample stays
the same, verifies all non-boot input vectors and updates the boot CRC.
The [review](activity/wait_review.py) checks the window, data pattern,
netlist, SPEF, corner and every instance total. [The independent
assembly build](../../programs/v10/wait.py) emits the same V10 bytes.
These measurements of modeled activity do not measure the actual supply
current on an FPGA or fabricated chip.

### Separate launch from service

Use the peak-profile source vectors already generated for each program.
Measure from the first edge following the accepted GO through the edge
that triggers the engines, inclusive. This includes the loader, MMIO
writes and group start. It excludes serial image upload, reset, warm-up
after FIRE and peer traffic. The [slicer](activity/launch.py) checks the
program hash, input history and launch length against the independent
CPU trace. The same 118-word input on both chips controls for software.
Use the tuned 205-word 2+2 and fast V10 programs for the practical
comparison. The output is energy per start, in nJ.

```sh
A="$I/activity"
for mode in compatible matched; do
  python3 -IB "$A/launch.py" "$O/normal/$mode-peak" "$O/start/$mode"
  python3 -IB "$A/estimate.py" "$P" "$O/start/$mode" "$O/start-power/$mode" --side typ --side slow --side fast
done
```

Use release and strong on the reference chip. The direction of a
launch-energy change can depend on which program is used for comparison.

### Delay sensitivity during service

Run [the propagation translation](../propagation/README.md) for this
layout's typical corner into `$O/typ`. The [wrapper](activity/delayed.py)
moves each output delay inside the corresponding instance so that the
VCD exposes the delayed output pin. Each receiver keeps its interconnect
delay. The [estimator](activity/estimate.py) requires a complete annotation
and checks all public samples, release counts and settling in the same
window used for ordinary activity. Use fresh folders for each profile.

```sh
python3 -IB "$A/delayed.py" "$O/typ" "$O/delayed"
for mode in matched expanded; do
  for profile in peak reserve; do
    k="$mode-$profile"
    python3 -IB "$A/estimate.py" "$P" "$O/normal/$k" "$O/timed/$k" --side typ --timed "$O/delayed"
    python3 -IB "$A/estimate.py" "$P" "$O/wait/$k" "$O/timed/wait-$k" --side typ --timed "$O/delayed"
  done
done
python3 -IB "$A/phase_review.py" --release
python3 -IB "$A/phase_review.py"
```

With limited scratch space, pass `--stream-vcd` to either estimator
command. This POSIX option uses a [FIFO](activity/trace_stream.py)
to compress the simulator output during replay. It removes only the
simulator date and preserves the same gzip settings. It compares the
SHA-256 of the decompressed archive with the original payload and checks
the clock header and first and last timestamps. In the GHX16 launch
control, the ordinary and streamed runs produced byte-identical
compressed traces, stimulus records, benches and typical power JSON.

Use strong on 2+2. The [review](activity/phase_review.py) reconciles the
two launch archives and checks delay-sensitive estimates against the
same activity window, SPEF, netlist, library and workload. The comparison
illustrates the sensitivity to one inertial delay model. Narrow pulses
can be filtered. Conditional paths share the translation envelope and
the functional models omit timing checks. Neither estimate is a bound
on glitch power.

## Reset and propagation

Set `RESET_WORK` to a separate workspace and `NGSPICE_BIN` and
`OPENVAF_BIN` to the local executables. Each run needs a unique label.

```sh
python3 -IB "$I/reset/run.py" check01 "$P" --workers 2
```

The [reset experiment](reset) checks static control connectivity,
projects loads from the routed implementation and runs selected device
and interconnect models. Treat these as targeted checks with the listed
models and stimuli. They do not establish power-on correctness for every
analog waveform. See [the netlist proof](../v10/netlist), [propagation
screen](../propagation) and [verification scope](../../docs/V10-verification.md)
for complementary digital checks and exact boundaries.

## Static grid and the current accounting check

The built-in IR report uses the flow defaults. Keep its metrics with
the layout. For a separate workload calculation use the resistance graph
exported from that same database with the [activity measurements](activity).
Read the [method and controls](activity/GRID.md) before interpreting the
numbers. From the root, check the two compact archives with

```sh
python3 -IB verification/implementation/activity/grid_review.py --release
python3 -IB verification/implementation/activity/grid_review.py
```

The [wait loop experiment](../../experiments/v10/wait/README.md) includes
the hardware results and intentionally failing cases.
