# Engineering progress

### 2027-01-01 — PPE-1 V10, four enhanced engines

At the owner's request the candidate lives on `codex/ppe1-v10` starting
at 31c4024ff537c6acdb2c0fb8d26d564d4a80f3fa. The personal 2+2 branch and
release tag are the comparison point. No change to the protocol scope,
host ISA, SRAM allocation, board pins, clock period or TT tile outline
is part of this experiment. The [decision record](DECISIONS.md) and
[comparison](V10.md) explain the choices and outstanding human review.

#### Inputs and functional regression

The worktree is `runs/v10/design`. In the commands below `V` denotes
its parent experiment directory, `REF` denotes the clean 31c4024 source
snapshot, and temporary output names identify actual runs. The scratch
directory contains large raw logs and intermediate variants. Use new
output directories when repeating the checks. The archived
[formal manifest](../evidence/v10/formal/inputs.sha256) and
[mapping table](../evidence/v10/frontend/synthesis.csv) identify the
chosen RTL and experimental controls. The [verification guide](V10-verification.md)
lists assumptions and tool versions.

* Ran `python3 -B scripts/digital.py g01` from the experiment workspace.
  It refreshed the RTL digests and ran `python3 -IB replay.py` in a
  manifest-checked copy. All 40 historical roles, 21 commands, 39 checked
  comparisons and the 10/100/10 reload sequence passed. The public
  cocotb run and the expanded engine programs are separate tests.
* Ran `python3 -IB verification/v10/software/test_images.py`. It checked
  1,024 accepted images, 40 rejection cases and 19 command-line cases.
  Replayed interleaved loading, the CPU pipeline and shifter options,
  program lengths, SPI phases and both ordinary and enhanced programs.
  The [software experiments](../verification/v10/software/README.md)
  preserve the image, MMIO and launch results. The additional 205-word
  ordinary program removed the apparent throughput advantage over 2+2.
  The 142-word control qualified only at the slower timing in the RTL
  sweep. See [the control experiment](../experiments/v10/control/README.md).
* Rebuilt all nineteen [mapping controls](../experiments/v10/README.md)
  with the same Tiny Tapeout synthesis configuration, pinned PDK and offline
  LibreLane image. Ran `python3 -IB scratch/frontend/prepare.py gplace1`,
  `python3 -IB scratch/frontend/collect.py gplace1` and
  `python3 -IB scratch/frontend/check.py gplace1` in the experiment workspace.
  The source replay regenerated all 19 sets of 11 Verilog files. The output
  netlists for 31c4024, J3, the FENCE-only revision and both fetch guards
  matched their independent full-flow synthesis products byte for byte.
  Every build contained one 1,024×32, one 512×32 and four 256×16 SRAMs.
  A separate sum of mapped instances times Liberty cell area agreed
  exactly with every stored area. The selected version mapped to 404,423.712 µm² with 3,088 registers.
  At equal optimization the two additional enhanced engines cost
  7,351.231 µm² (+1.85%) and 28 registers. The two-cycle options
  gave no launch advantage. The barrel shifter saved two clocks at a
  mapped cost of 3,105.913 µm². No instruction reordering is enabled.
* Ran `python3 -IB scratch/frontend/replay.py gplace1` to exercise the
  archived `experiments/v10/synthesis.py` checks in two batches with
  one CPU and 1,350 MiB per container. Each of the 19 Verilog netlists,
  19 JSON netlists and 19 statistics files matched the original build
  byte for byte. Ran `python3 -IB scratch/frontend/negative.py gplace1`.
  All six malformed controls were rejected, including a 0.0001 µm² discrepancy
  and a substituted SRAM type with the same total memory instance count.

#### Controller hardening and coverage after the owner's FENCE decision

The owner chose a new RTL build on 2027-01-01. The earlier pre-FENCE
hardware and power measurements are development history. The final CPU
input in this series has SHA-256
`36dc7336bfb3e30922ca5e85c0a1209dcdf0ef7318d6354f5f76dd5bddca271c`.
The source, formal fixtures and board reports have independent manifests.
Codex prepared the corrections, instrumentation, test cases, physical
variants, commands, analysis and documentation. Owner review of the code
and measurements remains pending.

* The initial instruction model omitted noncanonical FENCE fields.
  The word 0x0000008f exposed a write to x1. Stop the latched store
  on every decoded FENCE. The model compares opcode and funct3 while
  leaving rd, rs1, fm and both masks arbitrary. See the
  [base ISA ordering rules](https://docs.riscv.org/reference/isa/v20260120/unpriv/rv32.html).
  Software convention and hardware treatment of reserved operands are
  documented separately in [Programming](Programming.md).
* An arbitrary-ready experiment (`anyenc3`) found a rounded instruction
  request to 12 for a jump to 14. Running `scripts/diagfetch.py` from
  the V10 workspace reproduced an observable effect during normal boot.
  A jump to 0x1802 requested 0x1800, while rounded MMIO addresses for
  0x4052 and 0x4092 could set rejection diagnostics. Qualify both
  look-ahead and registered issue with the unrounded next PC. Retain
  the exception and the independent check on the link destination.
* `fullF1`, `gT1`, `fullG1` and `retireG1` exposed incomplete induction
  invariants. Impossible simultaneous decoder flags could reach the
  induction step. Added assertions relating branch flags to the opcode,
  the accepted PC and the saved instruction. These assertions are proved.
  No new environment restriction excludes those states. Repeating
  `verification/v10/run.sh` in `fullG2` passed, including the 1,030
  top assertions and the four-lane witness at half-step 1,048.
  `retireG2` reached all 27 dispatch and 64 effect goals. Its 36 short
  binaries comprise seven jump, seven FENCE and 22 trap cases.
* Ran `python3 -IB verification/retirement/stalls/run.py --replay`.
  [Stall safety](../verification/retirement/stalls/README.md) adds
  232 unbounded assertions with the first clock in reset. All 36
  bounded goals were reached. Each of three deliberate regressions
  produced a counterexample. The fixed-response effect bounds and the
  arbitrary-ready safety proof have different contracts.
* Ran `python3 -IB verification/retirement/ppe/check.py --replay`.
  The two complete 16-bit [decoding sweeps](../verification/retirement/ppe/README.md)
  cover 131,072 profile and word pairs from controlled states. All 11
  inductive properties and eight covers passed. A bad SAMPLE write was
  detected. A reset-to-load test distinguished SEAL validation failure
  from SEAL during execution and SEAL after a fault. The host writes zero
  to command bits 31:20. Hardware ignores those bits.
* `bash scripts/gtests.sh` ran the assembler, program and SPI checks,
  `verify/publicG1` and `gates/synthG1` (seeds 100403 and 100402).
  Both cocotb logs report 11/11 passes. The synthesis netlist matches
  the new full-flow step 06. A separate `retireG1` pilot in the first
  batch was inconclusive as described above. `verify/benchG1` checked
  all 512 replies per run. `verify/dutyG1` checked 103,140 positive and
  80,220 stress samples, including deliberate overruns.
* Ran `bash scripts/gbuild.sh` for the edge, encoding, redirect, fetch,
  confirm, wires, fast, match and quiet fixtures. All used the same
  eleven G1 Verilog files. The four edge-style images each returned
  288 reports at 50 MHz. The first redirect image observed non-fetch
  requests. The extra [fetch monitor](../verification/retirement/encoding/README.md)
  observed address-zero fetches and no out-of-window accesses across
  its 144 redirect trials. Replayed five monitor sensitivity checks and
  ran `bash scratch/stalls/watch.sh` on the synthesized monitor, including
  three deliberately broken cones. All three produced counterexamples.
  The confirm fixture matched 64 reports. The GPIO fixture checked
  525,418 samples each for expanded and compatibility workloads and
  32,768 phase samples. Every session required the original unconfigured
  PL, pin states, host boot identities and FTDI attachment after cleanup.
* Ran `python3 -IB scratch/frontend/activity/regenerate.py activity`.
  Fresh G1 firmware and RTL produced identical stable workload inputs
  for eight normal, four wait and two launch cases. All 94 stable file
  comparisons and all 18 service-vector archives matched. The new
  176,792-cycle and 130,327-cycle pin references agree with the old
  stimulus. Ran `verification/propagation/screen.py` on the new step 06
  netlist with `--control --high 10000 --jobs 1` in `verify/screenmapG1`.
  The normal run passed and the inverted comparison bit was detected.

### 2027-01-01 UTC · Four-PPE SPI regressions and fault recovery

The command and READ harnesses use the four enhanced PPEs at the
accepted MMIO boundary. The controller core is absent from their transition
systems. Codex used the G1 sources and the recorded tools. X
denotes the isolated region under runs/v10/scratch/power_check/extra.
The review folders are copies of completed runs. Human review is pending.

```sh
python3 -IB verification/commands/run.py "$X/cmdfinal1" --review
python3 -IB verification/commands/run.py "$X/cmdspan1" --review --span
python3 -IB verification/quad/run.py "$X/quad01" --review
python3 -IB verification/service/run.py "$X/service01" --review
python3 -IB verification/recovery/run.py "$X/arb06" --review --replay
python3 -IB verification/recovery/direct.py "$X/arb07" --review
python3 -IB "$X/safety.py"
python3 -IB verification/recovery/direct.py "$X/pdr"
```

All 25 BTOR2 models matched fresh elaborations. The reviews checked the
original exact-bound SAT logs and replayed all nine negative controls
with btorsim and Icarus. The four JSON summaries were byte-identical
to the archive. The recovery review reproduced both archived summaries.
The three pin witnesses at half-steps 83, 85 and 111 passed Icarus
replay with another 16 idle clocks. Fresh recovery SBY safety at depth 6
proved all 12 assertions by induction, with an identical SMT model and no
environment assumptions. The local safety script ran the original
recovery builder and `sby -f -j 1 run.sby safety`. An independent fresh
ABC PDR run proved all eight properties with twelve free pin inputs
and zero assumptions. The AIG and mapping matched the archive. The
solver reported frames 8, 0, 7, 0, 11, 8, 8, 8 in this run. Frame
numbers describe proof search and do not bound the safety guarantee.
The fresh PDR log and result are in pdr/direct/logfile.txt and
pdr/summary.json. Wall time was 31 minutes 10 seconds. Peak RSS was
1,200,764 KiB.

The board schedule reader initially stopped at its RTL identity
check. At the time of this review the full and matched measurements
identified the previous controller. Their only differing RTL file
was picorv32.v.
The previous controller snapshot came from gates/synth02. All recorded
source digests were checked without changing any measurement. The old
schedules can support their original fixture only. The G1 schedule suite uses the new measurements from both fixtures.

Codex ran the following SPI cadence checks.

```sh
python3 -IB verification/cadence/run.py --symbolic --replay
python3 -IB verification/cadence/run.py "$X/edges01" --review
python3 -IB verification/cadence/period.py --symbolic --replay
python3 -IB verification/cadence/period.py --mixed --symbolic --replay
```

All six normal and early-sample models were rebuilt and evaluated with
decision diagrams at half-step 712. Each normal failure function reduced
to false. Each early-sample control matched its complete expected failure
set. The fixed-period audit also rechecked the old SAT logs. All pin
replays and terminal polarity checks passed. These are bounded checks.

For the previous board data, the original schedule driver functions
regenerated all 129 models. All logs, four-state replays and per-case
records matched. The 128 regular cases closed. The delayed control
reproduced mask 1111. Five independent btormc searches for peak-00-00,
peak-15-11, reserve-00-00, reserve-15-11 and delay_control returned the
same results at half-steps 694, 700, 758, 764 and 694 respectively.


The first PDR and mixed-period attempts used local virtual address
limits. Yosys aborted during model generation. Repeating without the
address-space limits succeeded on the same sources. Scratch logs
direct.log and mixed.log record the failed launches, followed by
pdr.log and mixed2.log. The board schedule identity check failure is
preserved in sched02.log. The archived measurements and original hashes
were preserved. The scratch reconciliation log records the final checks.

#### Remapped implementation checks before detailed routing

* Ran `scripts/ginit.sh` for both expressions, followed by
  `scripts/gedge.py gqc1 ge1` and `scripts/gpack1.py ge1 gpkg1`.
  Moving two registers by two rows reduced the worst narrow window
  from 70.72% to 64.80%. The first extraction of the Tcl plan missed
  the new signal branch script. After including it, DEF, netlist,
  OpenDB and terminal plans matched the experiment byte for byte.
  The SDC differed only by the creation date. A placement trial with
  a requested clock site in a blocked area failed before routing.
  It was repeated on legal rows. The original logs remain in the
  experiment directory.
* Ran `scripts/gclosure.py` on six placement variants and
  `scripts/gpower.py` on four clock sizing variants. Selected candidates
  for complete runs with `bash scripts/gstart.sh gaeco4 ghx1`,
  `bash scripts/gstart.sh gaeco5 ghx2` and
  `bash scripts/gstart.sh gpw3 ghx3`. The last version reduces drive
  on 266 clock leaves after excluding timing-sensitive endpoints.
  Its preliminary fast-corner estimate was 13.5245 mW versus 13.6762 mW
  for gaeco5. These are vectorless selection estimates. Each clean
  build started at synthesis. The 44 frozen inputs per project passed
  identity checks. The three step-47 layouts each passed 9,962
  four-state comparisons, including detection of the X-only control.
* Ran `bash scripts/gpilotnet.sh 1` using GHX2 steps 06, 13 and 47.
  The mapping bridge verified 107,411 pin connections. Three ABC
  comparisons passed and the OE corruption changed output 9265.
  The word miter passed 10,704 comparisons, the arbitrary startup
  check passed 9,341 obligations and 12 PDR invariants held, with
  ten covers. The first dual-parser replay failed on stale packed
  input order. `python3 -IB scripts/gwitness.py` matched all 3,492
  inputs by name and index, checked the 68 latch positions and
  reverse-mapped both assignments exactly. Twenty-seven bit positions
  moved. Repeating `verification/implementation/frontend/run.py --capture`
  with `verify/preG1-netlist` and `verify/predualG2` proved the 3,819
  comparison points and reproduced both excluded states in both modes.
  `scripts/gset_pilot.py presettG1 ghx2` checked 14 sequences with
  1,137,899 samples and 27,309,576 pin bits at step 47. These are
  preliminary checks. Only the final filled netlist can close the
  implementation audit.
* The reset extractor expected one high-drive tied flop from the
  previous mapping. G1 has two, on gate[3] and gate[7]. Check their
  exact instance and Q names and retain each library capacitance.
  Replayed `bash scripts/resetG.sh release75c base01 2` in a separate
  workspace with the original 2+2 input view hashes. Across 1,849
  SPICE trials all numerical fields and the summaries agreed. The deck
  digests changed with the work directory. Preserved the earlier
  records and included the fresh evidence on the V10 branch.
  `python3 -IB verification/audit.py --only release` passed.

#### Formal models and counterexamples

```sh
bash verification/v10/run.sh "$V/verify/fullG2"
bash verification/retirement/run.sh "$V/verify/retireG2"
python3 -IB verification/quad/run.py "$V/verify/quad01" --review
python3 -IB verification/service/run.py "$V/verify/service01" --review
python3 -IB verification/service/schedules.py "$V/verify/schedG1" --jobs 3
python3 -IB verification/service/schedules.py "$V/verify/schedG1" --jobs 2 --review
python3 -IB verification/commands/run.py "$V/verify/cmdfinal1" --review
python3 -IB verification/commands/run.py "$V/verify/cmdspan1" --span --review
python3 -IB verification/review.py
```

The quad, service and command jobs were also launched by case. Review
regenerates their fixtures and checks stored solver results and witness
replays. The final RTL suite reached 133 coverage goals in 17 jobs,
passed 18 induction/PDR jobs and 12 bounded jobs, and detected nine
deliberate errors. Earlier inconclusive runs were excluded. The
[retirement jobs](../verification/retirement/README.md) checked a shared
69-condition dispatch relation, six bounded instruction classes, 91
covers, 36 directed programs and a wrong-register mutation. Extending
the scope to actual writeback exposed a link-register update on a
misaligned taken jump. JAL and JALR cases and aligned controls were
added before freezing the source.

The four-lane READ model passed four timings and rejected two faulty
controls. The service model established cold start and five closure
steps and rejected a corrupt memory word and an insufficient tail.
All 128 fixture schedules passed. A one-clock generator perturbation
failed. The [command jobs](../verification/commands/README.md) found
a separate overconstraint on retained, disabled internal data after a
31-bit READ abort. Both 5/4 and 6/4 witnesses passed the corrected
entry and exit predicate, which still requires all released outputs.
One-clock release and a flipped response produced counterexamples.
The independent prefix extension closed at 648 and 712 half-steps,
including absent lanes. A one-clock gap closed at step 2. The 13-bit
disable mutation failed and its corrected replay passed. The initial
record auditor looked for a response mismatch in this negative control.
Inspection of the witness showed a final status mismatch instead. Updated
the auditor to check length, opcode, readiness and both exact masks. All
four prefix records, seven command records and previous proof families
passed the audit. The stored solver queries and outcomes were unchanged.
See the same guide for exact assumptions and bounds.

After reacquiring both expanded and matched measurements, ran
`bash scripts/gsched.sh`. The G1 run and the separate review each
reproduced all 128 passing schedules and the expected failed mask 1111
for the delayed control. Compared with sched02, the only changes in
the archived schedule summary are the two input measurement hashes.
Ran `python3 -IB verification/audit.py --only rtl --replay` again.
The first attempt also requested the final implementation's startup
file before that build finished. Grouped that file with the other
implementation checks. The separate RTL replay passed, including
the symbolic edge test. The full audit still checks startup.

Rebuilt all 25 exact-bound BTOR2 cases with fresh solver searches
between 08:48 and 11:24 UTC. Ran `bash scripts/gsat.sh quad service`,
`bash scripts/gsat.sh cmd` and `bash scripts/gsat.sh span` concurrently
in the experiment workspace. Each job used one worker per suite. All
six quad, eight service, seven command and four prefix cases completed.
Sixteen positive queries closed at their requested bounds. Nine
negative controls produced the expected witnesses. Compared each
`summary.json` from `verify/{quad,service,cmd,span}G1` to its matching
archive with `cmp`. All four files were byte-identical. These searches
start at the accepted MMIO or service boundaries described above.

#### Extra checks for individual SPI edges

Generated the transition systems with the same RTL and the command
fixture recorded in the [cadence extension](../verification/cadence/README.md).
With a two-million-node working limit the first decision diagram
evaluation ran out of space. Increased the default limit to four million
nodes and retained the live roots during garbage collection. The local
`scripts/checkbdd.py` test reran the transition systems with undefined
behavior checks enabled and rejected both swapped predictions. Exercised
all 23 supported primitives on concrete bit vectors of widths one through
four. The witness checker adds a terminal counter so an earlier bad
frame cannot pass for the required result at half-step 712. It checks
the requested and opposite results on the same packet.

Ran `python3 -IB verification/cadence/period.py "$V/verify/variable01"`
and `python3 -IB verification/cadence/period.py --replay --symbolic`.
On the variable-period model the complete 280-bit packet space had no
failure at the group boundary. Requiring a premature PPE2 data sample
gave exactly the predicted Boolean function. All eight example traces
matched Icarus. The terminal simulator accepted each of the eight
expected results and rejected each converse. This is a bounded
decision diagram result, without a separate SAT search on variable
periods.

#### Independent RTL reading

In the earlier pre-FENCE KHX6 study, ran the production capture and word check and then
`python3 -IB verification/implementation/frontend/run.py --capture "$V/verify/khx6-netlist" "$V/verify/dual01"`.
The [method](../verification/implementation/frontend/README.md)
compares the normal elaboration with Slang. Early work in fcheck01
assumed a disabled latch enable for the missing CPU width code. Slang
marks the enable X. The final miter verifies the raw enable and tries
both its original behavior and arbitrary retention on that code.
The unrestricted queries in fcheck02 and fcheck03 produced two
counterexamples. Replaying the bit assignments identifies differences
in the memory requests on a multi-hot CPU state and in the memory size
on an inconsistent load issue. The observer run choice02 showed that
an instruction request can still be present in load state at step 7.
Choice03 showed that the store decoder can change after issue.
Checking the controls at their consumers avoids both invalid assertions.

The native and Slang observer jobs in dual01 each passed two unbounded
PDR checks with only the initial reset assumed and reached thirteen
covers by step nine. At the combined cut, the enable, CPU reset and
3,819 data and state comparisons passed under both treatments of the
missing case. The negative tests reproduced both original discrepancies.
Also repeated the observer jobs and verified the Slang JSON digest
from a second temporary directory. The new comparison preserves
the existing gate and reset proof boundaries.

#### Recovery without a fixed master calendar

The initial PDR pilot in `verify/arb02` proved seven properties with
an eighteen-clock idle interval. The first build had also turned on
FORMAL inside the design sources and stopped on an unrelated missing
include. Restored the normal Verilog front end for the DUT and used
`read_verilog -formal` for the observer only. An auxiliary cover
that allowed an initially nonzero status byte at idle was uninformative
and was removed. The three adversarial witnesses remain.

Generated `verify/arb06` using `verification/recovery/build.py`.
Ran `sby -f run.sby safety` and `sby -f run.sby reach` there. The
new proof directly checks the ROM, guard and countdown relationships.
It establishes a fourteen-clock idle bound, including synchronization,
from arbitrary serial activity. The stronger release implication needs
one sampled high CS value four samples earlier. The three cover hits
are at half-steps 83, 85 and 111. See [the bounds and assumptions](V10-verification.md#recovering-from-arbitrary-input-histories).

Replayed the three traces with
`python3 -IB verification/recovery/run.py "$V/verify/arb06" --review --replay`.
Then ran `python3 -IB verification/recovery/direct.py "$V/verify/arb07"`.
ABC PDR discharged eight assertions over the same initialized four
engines and router without supplying the countdown, legal instruction
set or control invariants. Checked the AIG and Yosys map for twelve free
peer bits and no assumptions. The idle property closed in solver frame
95. Intermediate per-output timeouts were retried by ABC and all eight
outputs have explicit proofs. This independent run took 851 seconds.
The [second record](../evidence/v10/recovery/direct.json) preserves
source and model hashes, solver versions and the frame for each property.

#### Board evidence

The [board cases](../verification/v10/board/README.md) used seed 100403.
The reference and final V10 each passed 288 records. The twelve-boot
monitor checked 176,792 cycles and 576 SPI observations. Independent Pi
GPIO reads and the synchronous fixture are described separately in
[the test record](V10-verification.md#fpga-and-digital-tests).

```sh
python3 -IB verification/v10/performance/check.py --simulate --reference "$REF"
python3 -IB experiments/v10/control/check.py --simulate --reference "$REF"
python3 -IB programs/v10/wait.py "$V/spi/quiet1"
python3 -IB experiments/v10/wait/check.py --simulate
```

In the private bench directory each `bash host/sequence.sh` used a
guarded JTAG and GPIO fixture and checked the previous session's cleanup.
The reference, matched, expanded and tuned measurements retained 179,
151, 189 and 145 reports respectively. After building the optional
wait loop, the additional expanded run passed both 128 MiB throughput
profiles. Of 189 paired G1 reports, 155 were identical. The other 34
were failures on both builds, including one smoke case, 12 grid cases,
19 boundary cases and two captures. Eight rotations per bitstream of four additional
cases captured 4 MiB. The 4/4 and 5/3 overspeed failures varied on
the same bitstream. The 5/4 and 6/4 captures agreed throughout. See
[the wait trial](../experiments/v10/wait/README.md). Each session
verified unconfigured PL, restored pins and FTDI and unchanged boot
identities. No persistent board image was installed.

The wait run lost host name resolution after completing the second
reserve batch. Retained the first segment, verified the recovered
reports and rechecked the board state before loading the same volatile
bitstream for the remaining batches. Rechecked the combined sequence,
including the reserve batch, against the fixture and its hashes.
The first board audit rejected the J3 bitstream identities. Rebuilding
the G1 records also exposed a change at byte 162 of the deliberate
4/4 smoke failure. Both runs failed all 128 groups with equal counters
and the same differences from RTL at offsets 160–163 and 172. The
signature includes several signals. Its change alone does not isolate
a physical cause. The two failing short captures differed in 99 and 42
PPE1 bytes respectively. Retain the negative controls and the exact
archived bytes separately from the passing nominal measurements.

Ran `python3 -uIB scratch/frontend/wait/prepare.py finish --simulate --out second`
in the workspace. Copied the checked initialization record and wait
checker into the branch. Repeated the wait simulation and ran
`python3 -IB verification/audit.py --only board` successfully. The
hardware reports retain the overspeed errors. `scripts/gdeliver_board.py`
packaged and rechecked the three measured volatile images, all eleven
RTL files and their workload inputs outside the Git repository. The
local 45-file ACZ702 archive has SHA-256
`e11556bdba75b012a5b2be0f8019751f00c508ddfac922e2438be9f8ba5dfd23`.

The prior decoded text report retained four earlier Pi wall-clock
rates. Regenerated it using `verification/v10/performance/check.py`
and compared every byte with the independent source-reference run.
The FPGA ticks and payload rates were unchanged. The board audit now
compares the whole decoded report to the stored text on each run.

#### Reserved arguments and delayed memory responses

Ran `python3 -IB verification/retirement/arguments/check.py`
with seed 3310 and Icarus 14.0. [Raw commands and stalled
decode](../verification/retirement/arguments/README.md) cover
255 nonzero argument high bytes with selected low bytes, legal FIFO
overlap and recovery, plus 14,831 distinct controller instructions.
These included 12,277 FENCE words and 2,554 traps. Both a prior
load and a prior store reached all five response-delay classes.
Four deliberately incorrect variants failed as expected. Unused
argument bits are documented separately from illegal instructions.
The directed sample supplements the arbitrary-ready safety checks.

#### Additional SDK checks on the G1 RTL

A C++ client in `scratch/stalls/last` reproduced two interface failures
with the original helper. A descriptor of length 65,539 passed its low
16 bits to START, launching a resident three-word program. Under a
stream lease the controller rejected commands while the helper returned
success using an old SEALED or DONE status. The new SDK validates the
descriptor and checks access before issuing commands or consuming status.
It preserves sticky rejection for caller diagnosis and checks the fault
bit after START. No controller RTL or measured SPI program changed.

Ran `python3 -IB sdk/firmware.py`, `python3 -IB sdk/firmware.py --checked`,
`python3 -IB v9/build.py`, `cmp v9/build/sync/boot.hex test/group.hex`
and `python3 -IB verification/retirement/sdk/check.py`. The historic
demo and V9 sync replay use the original header from experiments/v8,
identical to 31c4024's sdk/ppe.hpp. The checked client ran on the
G1 controller and portable memory. Two 1,025-clock pulses, 18 allowed
commands, one deliberate raw rejection, error recovery and a silent
one-word image passed. Both newly compiled MAC demos matched the
original trace hashes across 30,910 and 3,091 MAC edges. These are
simulations. The V10 ACZ702 captures identify their own firmware.

Three copies in `scratch/sdk-regress` exercised the same checked client
with the original header, the access precheck removed, and the
post-START fault test removed. They stopped on error 2, an unexpected
stream command and error 12, respectively. Repeated
`python3 -IB verification/audit.py --only rtl --replay` and
`python3 -B scripts/digital.py g-sdk` after these changes. The expanded
suite passed. The fresh protocol replay passed all 40 historical roles,
21 commands, 39 comparisons and 10/100/10 reload.

#### Pin comparison

Ran `python3 -IB verification/implementation/activity/pins.py --record "$V/activity/v1" "$V/activity/idle8/work"`.
The six regular and three wait configurations at both rates passed frame,
address, pin and payload checks. A second recording after strengthening
the checks gave identical hashes. The 205-word control keeps the last
bit driven for one extra clock on two lanes at 6/4. See the
[cycle comparison](V10-verification.md#data-and-direction-after-read).
The service traces and the FPGA reports have different observation
windows.

#### Physical diagnosis

The JHX1 flow stopped at step 62 after clean detailed routing and
antenna checks. One clock driver had ten loads including four protection
diodes, against the library limit of eight. Two long lines exceeded
0.300 pF. JHX2 and JHX3 showed that correcting selected pins alone
could still leave other violations. The [original per-corner
reports](../evidence/v10/electrical) retain the failed counts, measured
loads and critical pins. All use the same PDK, library and active SDC.
No rule was waived. The KHX studies adjusted the clock tree and signal
launch/load locations and checked the entire design after routing.
Pre-antenna screens were used only to rank experiments.

Rechecked the pre-existing and new protection diodes separately with
`python3 -IB verification/implementation/diodes.py --record "$P" --out "$OUT"`
for each project. Here `P` contains `runs/wokwi` and `OUT` names the
individual JSON file. Verified the three DEF snapshots for original
placements and signal terminals. The reference had 15 diodes before
detailed-route antenna correction and 79 at fill. JHX1 had 26 and 84.
During the KHX4 experiment the first post-route antenna round reported
92. This count includes the 26 earlier diodes. The increment was 66.
Use the [final counts](../evidence/v10/diodes) for comparisons.

The reference power run stopped at a 100.38 nW discrepancy between
two printed totals. Recounted every instance, checked both summary
methods and added deliberate corruptions in
`verification/implementation/activity/test_accounting.py`. The corrected
typical reserve power totals 14.25815177 mW. On the supply grid, zeroing
the explicit powers left a background load. Verified the differential
drop against independent nodal solves. The reference passed 18 operating
points and the doubled-power control. See [power accounting](../verification/implementation/README.md#checking-reported-power)
and [the DC experiment](../verification/implementation/activity/GRID.md).

In the experiment workspace ran
`bash scripts/eh.sh history4 khx4`, `python3 -IB scripts/histpack.py khx4`
and the corresponding KHX5 checks. KHX4 was the first V10 run to
complete the full 79-step hardening flow. It passed all three electrical
rules at each corner. The clock fanout was six. Worst fast loads
on the two previously failing outputs were 0.130193 and 0.120640 pF,
with the 2× driver limit of 0.600 pF. The design reached 2.892914 ns
setup and 0.110221 ns hold at 50% duty. The 33-point sweep placed
the limiting setup at 1.892913 ns at 45% duty, below the 2 ns
engineering goal. KHX5 passed the preliminary routing screen and
reached 3.085730 ns nominal setup. Six diodes on the six-sink
`_54196_/Y` gave twelve loads against eight at all three corners.
The step-62 failure and exit code 2 exclude it. A branch buffer for
the four remote sinks was evaluated separately.

#### Detailed routing on the new G1 mapping

After step 49, `python3 -B scripts/early.py ghx1 gsamp1` screened the
detailed route without antenna corrections. The first GHX1 estimate
gave 2.555680 ns setup and 0.128518 ns hold. GHX2 gave 2.315731 and
0.135975 ns. In both cases ten slow-corner transition failures traced
to two drivers, _46880_ and _30281_. Larger fanout on _30281_ affected
seven sinks. GHX1 also exceeded the 0.300 pF limit at place14209/X.
After antenna repair, the complete GHX1 run rejected this build at
step 62. The 78 diodes left all fanouts within eight. The worst
capacitance at that pin was 0.353240 pF and the ten transition
failures remained. See the [three corners](../evidence/v10/electrical/ghx1.json)
and [diode count](../evidence/v10/diodes/ghx1.json).

Repeated Metal2 conflicts in the first three detailed routes motivated
two local placement experiments. Ran `scripts/gspace.py gspace2 1 size`
and `scripts/grelieve.py grelieve3 1 place12050 place14209` with
`python3 -B`. These moved 48 and 98 signal gates, respectively, and
increased drive on long nets identified in routing guides. Started
`bash scripts/gstart.sh gspace2 ghx4` and
`bash scripts/gstart.sh grelieve3 ghx5` from synthesis.
The first screening experiments also identified a weak buffer after
a guide change. Rechecked the guides for each new drive choice.

Ran `bash scripts/gscreen.sh 'grt1 1 1' 'grt2 2 1'` and
`bash scripts/gpads.sh 'gpad1 2 0 1' 'gpad2 2 1 1'`.
Both selected plans increase drive on the two slow NOR gates, split
five loads behind a new buffer on _30281_, and rebalance the path
through _47137_ to _56614_. The second plan also repositions both
buffers on five output paths. Started `bash scripts/gstart.sh grt2 ghx6`
and `bash scripts/gstart.sh gpad2 ghx7`. Every trial used the same
RTL, PDK, clock and electrical limits. The step-47 four-state check
passed for all seven layouts. The original JHX1 names refer to the
earlier mapping. The electrical archive keeps the two sets separate.

The final [GHX2](../evidence/v10/electrical/ghx2.json) and
[GHX4](../evidence/v10/electrical/ghx4.json) extractions both met
capacitance and fanout but failed ten transition checks. Their setup
and hold slacks were 2.306640 / 0.125827 ns and 2.318367 / 0.132398 ns.
Stopped the superseded GHX3 route in iteration 56 after seven hours.
It still reported seven conflicts at iteration 55. Kept the last
reports in `$V/reports/ghx3/stop56` and the full container log in
`$V/logs/ghx3-rescue`. Exit 137 is an interrupted trial.

Several terminal sessions ended with status 143 while their containers
continued. For those runs, reattached with `docker logs --follow` and
`docker wait`, then used `python3 -IB scripts/runcode.py "$t"` to
check the surviving log prefix, run identity and recorded exit status.
No completion was inferred from the presence of a layout file.

Ran `bash scripts/gtry.sh 8 gch1`, `bash scripts/gtry.sh 9 gnear2`
and `bash scripts/gtry.sh 10 gnear3`. GHX8 spread 191 cells across
four congested regions. GHX9 aligned four data and mask drivers with
the SRAM, moved _31108_ and increased drive on _51069_. GHX10 also
increased drive on _46931_, _47000_, _46997_ and place11231.
This followed the first GHX6 extraction, which had no electrical
violations but only 2.954638 ns of setup slack through _46931_
before antenna repair. All three passed the step-47 screen.

#### G1 physical checks and margin targets

GHX6 completed with 77 diodes. The [final extraction](../evidence/v10/electrical/ghx6.json)
passed slew, fanout and capacitance at all three corners. Ran
`bash scripts/post_audit.sh ghx6 layout timing` and
`CHECK_PAIR=1 bash scripts/post_audit.sh ghx6 precheck`.
The paired local precheck passed ten checks with no markers in
the three DRC reports. Nominal setup and hold were 2.949858 ns
and 0.131087 ns. At 45% high time the setup minimum dropped to
1.949858 ns between pipe_io.rn[0] and ports.mapped[14]. All 30
cross-RC samples were nonnegative. Kept GHX6 as a control because
the 33-view duty sweep missed the 2 ns engineering target. The
optimization gate rejected it even though LibreLane returned zero.

The first GHX7 estimate gave 2.807632 ns through _46931_ and
0.132452 ns hold. To increase margin on the other endpoint group,
compared single-buffer positions with
`bash scripts/gshore.sh 'gshore1 0.088 4 1 30' 'gshore2 0.071 8 0 25 _31691_'`.
The first pilot reduced the driver-to-buffer distance for paths
with a single final mux and retained size-four drivers. The second
used size eight and increased the provisional mapped cell area
by 56.2464 µm². Started `bash scripts/gtry.sh 11 gnear4` and
`bash scripts/gtry.sh 12 gshore1` for full routing.

GHX5 still had three conflicts after more than seven hours in detailed
routing. Stopped that superseded trial at iteration 60, retaining exit
137, its full log and the latest reports under `$V/reports/ghx5/stop60`.
GHX7 passed its [three nominal RC corners](../evidence/v10/electrical/ghx7.json)
with 86 diodes, 2.810320 ns setup and 0.131287 ns hold. Its
`bash scripts/post_audit.sh ghx7 layout timing` sensitivity sweep
revealed 2.555467 ns slew against 2.507400 ns at _36506_/B when
both R and C were raised by 5%. The driver of _26136_ was a
minimum-size NOR4, _48983_. Added drive there and on other loaded
NORs and ran `bash scripts/gtry.sh 13 gshore3`.

GHX8 gave zero electrical violations before antenna repair. After
inserting 60 extra diodes, its [final fanout checks](../evidence/v10/electrical/ghx8.json)
failed at all three corners. [The load counts](../evidence/v10/diodes/ghx8.json)
were seven signal sinks plus three diodes on wire19587/X and five
plus four on place15198/X. The limit remained eight. The trial
stopped at step 62. Checked two plans with separate branches to
the southern group of four loads on net19586 and the eastern four
on net15198.

Ran `bash scripts/gtry.sh 14 gbr1` to combine both splits with the
stronger NOR drivers. GHX11 had a preliminary 2.961291 ns setup
path via _31646_, _31661_ and _46944_. The gbr3 and gbr4 generators
rejected an unavailable size-two O21AI before routing. Retained the
O21AI cell and increased drive on _31646_ and _46944_ instead.
Ran `bash scripts/gtry.sh 15 gbr5`. GHX13's first extraction gave
2.994953 ns on uio_out[5] and 0.139223 ns hold. Moved the first
buffer closer to the mux on each of five two-buffer paths and
ran `bash scripts/gtry.sh 16 gio1`. GHX9 and GHX10 were still
in their 53rd routing iterations with unresolved conflicts. Stopped
these two older trial containers to free memory for the combined
repairs. The last detailed reports are in each trial's `stop53`
directory and the interrupted runs have exit code 137.

The final [GHX11](../evidence/v10/electrical/ghx11.json) and
[GHX13](../evidence/v10/electrical/ghx13.json) runs passed the three
electrical corners but missed the 3 ns nominal setup goal by 3.437 ps
and 4.770 ps respectively. GHX11 also failed the extra R+5%, C+5%
test at _36506_/B by 1.727 ps. GHX13 had positive transition slack
throughout the extra sweep. Ran `bash scripts/gtry.sh 17 gio3` to
combine the local placement density used in gshore3 with the nearer
first buffers and two branch splits.

GHX15 went from 3.029867 ns setup before antenna repair to
[2.856878 ns after it](../evidence/v10/electrical/ghx15.json).
The [diode inventory](../evidence/v10/diodes/ghx15.json) showed three
additional diodes on the clock port. Its input load rose from
0.215597 to 0.231488 pF. Clock arrival at _56626_ moved from
11.553906 to 11.731104 ns on the slow-corner falling edge. The
data path from Q to uio_out[5] changed by less than 4 ps. The
nominal electrical checks still passed, but the 55% high-time
setup margin was only 1.856878 ns. Kept the antenna repair and
rejected that layout.

### 2027-01-02 UTC · Selected G1 implementation and independent checks

[GHX14](../evidence/v10/electrical/ghx14.json) reached 2.986888 ns setup
and 0.133412 ns hold. [GHX17](../evidence/v10/electrical/ghx17.json)
reached 3.041364 ns setup and 0.078364 ns hold. Both missed a margin
target. Stopped the remaining GHX12 trial in routing iteration 60 with
two unresolved conflicts after qualifying GHX16. Saved its reports at
`$V/reports/ghx12/stop60`, keeping exit 137. Closed the obsolete
GHX3 terminal observer after checking the independent container status.
Only completed hardens are candidates.

Selected **GHX16** from `bash scripts/gtry.sh 16 gio1`. The full flow
started from the G1 RTL, with no restart state. The [input manifest](../evidence/v10/physical/selected/frozen.json)
covers the physical plan, template and six-SRAM project. Ran
`bash scripts/post_audit.sh ghx16 layout timing`,
`CHECK_PAIR=1 bash scripts/post_audit.sh ghx16 precheck`,
`python3 -B scripts/select.py ghx16` and
`bash scripts/goutputs.sh ghx16 layout`. The old plan was saved in
the experiment archive before replacing it in this branch. No change
to main, the release tag, the 8×4 outline or 20 ns constraints.

* The [three-corner extraction](../evidence/v10/electrical/selected.json)
  passed fanout, load and slew with 66 diodes, including 47 added during
  repair. Setup and hold minima were 3.056679 ns and 0.135057 ns at
  50% duty. At 45 through 55% high time, in one percentage point
  increments, the 33 views gave 2.056679 ns and 0.135057 ns.
* The independent R and C perturbations at the two extreme duties gave
  [30 samples](../evidence/v10/physical/selected/cross-rc/worst.json)
  with worst setup 2.001364 ns and hold 0.131250 ns. The minimum
  transition margin was 0.129739 ns. The [local precheck](../evidence/v10/physical/selected/precheck.json)
  passed ten checks with no markers in any of the three DRC reports.
* Ran `bash scripts/glab_group.sh ghx16 reset logic normal`.
  The final-netlist check passed three mapping boundaries, a
  10,704-comparison word proof, 9,341 reset checks, twelve PDR
  invariants and ten gate-state covers. The deliberate OE change
  produced a mismatch at output o9265 as required. Fourteen
  initial-state sequences compared 1,137,899 samples covering
  27,309,576 public bits. See the [scope](V10-verification.md).
* Ran `bash scripts/glab.sh ghx16 prepare` and
  `bash scripts/glab_group.sh ghx16 streams`. To avoid storing eight
  uncompressed delayed traces at once, added an optional FIFO to the
  VCD writer. Ran `bash scripts/stream_check.sh` to verify that the
  ordinary and streaming runs agreed byte for byte on the bench,
  compressed waveform, stimulus JSON and typical launch-power record
  for the 17,504-sample compatible control.

#### G1 regression and measurement audit

Ran `bash scripts/goutputs.sh ghx16 logic` and
`bash scripts/goutputs.sh ghx16 gate reset normal ram timed`.
Both RTL frontends matched 3,819 cut points under the documented
decode invariant. Reproduced the two out-of-domain witnesses. The
four-state tests passed all eleven cases at each of RTL, synthesis
and post-route with the [same tick records](../evidence/v10/netlist/gates.json).
The release analysis covered 456 windows over 57 timing views.
The worst same-view gap was 19.571955 ns. Even across views, the
previous data stayed stable for at least 18.345173 ns after OE release
in this model. No earlier data transition was reported.

The launch wrapper was edited in place while three previously
launched groups were running. The old shells read a stale offset
after the final command, producing an unexpected EOF at line 42.
The reset and gate subcommands had already passed, as had all seven
normal activity groups. Retained the nonzero wrapper statuses and
checked the current file with `bash -n scripts/glab.sh`. The independent
packaging checks validated the gate logs and input digests, reset
reproduction file, all activity records and waveform hashes. Ran
`python3 -IB scratch/power_check/final/check_power.py ghx16` to
compare all 50 power records against the raw STA logs, 88,188
instances, layout, extracted parasitics, stimuli, timing windows
and energy conversion. The matched service windows included 512
bytes and 46,144 or 50,240 clocks. The typical zero-delay estimate
fell from 14.2950 to 13.5686 mW for peak and 14.2582 to 13.4642 mW
for reserve, comparing the tuned 2+2 and four-enhanced programs.
These are internal power estimates. For a software-independent
control see the same-image rows of [the physical report](../physical10/README.md).

Ran `python3 -IB verification/audit.py --replay --only rtl --only board --only release`
on the V10 worktree. The three groups passed. Replaying the archived
board records does not reprogram the fixture.

Ran `bash scripts/parallel_common.sh` to check the common 130,327-sample
trace at 9, 10 and 11 ns high time on each translated netlist. Checked
the probes against the original files before pairing those results
with the 176,792-sample release tests from the propagation jobs. Ran
`bash scripts/glab_group.sh ghx16 grid` and
`bash scripts/goutputs.sh ghx16 grid comparison`. The [DC checks](../verification/implementation/activity/GRID.md)
covered 36 operating points plus doubled-load and zero-load controls.
The maximum modeled loss among normal cases was 0.81032 mV. Dynamic
supply excursions and package effects remain outside the model.
The [354 comparisons](../evidence/v10/comparison.csv) also show the
matched peak result with inertial delays, 14.5150 to 13.7942 mW.
Routed active area increased 0.93% over the release while the outline
remained fixed. This metric includes physical cells added after synthesis.

Ran `python3 -B scripts/digital.py g-final` in the workspace. The
functional snapshot passed 40 baseline roles, 21 commands, 39
comparisons and a 10/100/10 reload. Ran `python3 -IB scripts/check_links.py`
and `python3 -IB scripts/cleanindex.py` before staging. For the remaining
records use `python3 -IB verification/audit.py --replay --only implementation --only selected`
and review the complete manifest with `python3 -IB verification/audit.py`.
The [hosted build check](../verification/implementation/README.md#github-actions-identity-check)
must use the branch commit that produced the artifacts. The local
report alone cannot certify a GitHub Actions result.

AI prepared the repairs, experiments, test harnesses and documentation,
operated the fixture, ran the toolchain and reviewed the evidence.
Independent human review of the selected G1 implementation, board
measurements, limits and manufacturing decision remains pending.
There has been no promotion, competition submission or release tag
change for this candidate.

#### Extracted margin and switching experiments

For KHX4 and KHX6 ran `bash scripts/post_audit.sh "$t" layout timing`
and `CHECK_PAIR=1 bash scripts/post_audit.sh "$t" precheck`. Both
layouts passed connectivity, layout checks and all ten local prechecks.
The pin-label, CMOS5L and zero-area databases had zero markers. The
worst setup and hold for the four independent ±5% R and C perturbations
were 1.709073 and 0.108490 ns on KHX4.

KHX6 exited the full flow with code zero and had 85 protection diodes
including 26 from the earlier steps. The clock driver had six loads.
The two monitored signal loads were 0.375224 and 0.129608 pF. Repeated
the history4 extraction and checked the incoming DEF, timing reports
and diode terminals. At 50% duty it reached 3.116583 ns setup and
0.087290 ns hold. The 33 duty points reduced setup to 2.116583 ns
at 45% duty. Minimum hold was on the MAC idle shift from bit 5 to 6.
The RC perturbations gave minima of 1.982542 and 0.085790 ns. The
50% hold failed the 0.100 ns selection goal. KHX10 and subsequent
trials add a short delay at the sink of that path.

Screened smaller 1× clock buffers with the pre-antenna extraction
of KHX7. In the experiment directory ran
`python3 -B scripts/leaf_power.py samp7 0 16 23 32 250`,
`python3 -B scripts/leafsafe.py make` and
`python3 -B scripts/leafsafe.py samp7 1 2 4`. Reducing all 376 trial
leaves predicted a 0.169 mW typical saving but reduced slow-corner
setup from 3.1593 to 3.0373 ns. The second screen protected clock
launches on long paths and captures on short paths, and limited the
extracted load across eight early and complete layouts. A 278-leaf
trial gave 11.18410 mW against 11.31638 mW at typical and retained
3.1599 ns estimated setup. These are fixed-parasitic, vectorless
rankings. Rebuilding and rerouting the entire chip changes the wires.

Ran `python3 -B scripts/guideleaf.py kpw2 1 .153 2 south` followed
by `python3 -B scripts/harden.py kpw2 khx12`. Also built the 301-leaf
KPW4 trial with `python3 -B scripts/guideleaf.py kpw4 2 .153 2 south quad`
and launched `python3 -B scripts/harden.py kpw4 khx13`. KHX7 had
three new diodes on the six-load place14006 branch in the intermediate
repair databases. KPW4 splits its four remote sinks from the two local
sinks. Both clock experiments rerun the normal clock analysis,
electrical rules and antenna repair with unchanged clocks and limits.

KHX7 stopped at step 62, with nine loads against eight allowed on
place14006/X at all three nominal RC corners. The history4 extraction
confirmed six original loads and three diodes. Its 3.160851 ns setup
and 0.067734 ns hold are failed-run diagnostics. KHX6 was also used
to exercise `bash scripts/study.sh khx6 'logic'` before selecting the
new route. The two logic comparisons had 9,963 binary and 9,962
four-state observations. The word-level check had 10,704 predicates,
the initialization check had 9,341 and the recoding checks passed 12
PDR properties and reached ten covers. Fourteen initial-state replays
compared 1,137,899 pin samples (27,309,576 bits). These trial results
cannot certify a different route.

KHX8 completed hardening with no electrical violations. Ran
`bash scripts/eh.sh history4 khx8` and `python3 -IB scripts/histpack.py khx8`.
The intermediate screen before antenna repair had given 3.140244 ns
setup and 0.120412 ns hold. The final check gave 2.968076 ns and
0.119888 ns. Three additional diodes appeared on the clock input.
At the slow corner the arrival at the first register clock driver
output on the limiting uio_oe[6] path changed from 10.527882 to
10.697898 ns. This accounts for about 0.170 ns of the difference.
The check rejected this layout under the separate 3 ns goal.

On the lower-power KPW4 placement tried three other sites for the
existing 16× clock driver using `scripts/topclock.py` with targets
(565,510), (385,615) and (675,458) µm. The new global-route setup
estimates were 3.721544, 3.749259 and 3.703305 ns respectively, against
3.670036 ns. In KTC2 the clock input net's estimated load fell from
0.119920 to 0.054873 pF and the root output rose from 0.017845 to
0.083854 pF. The experiment redistributes load and leaves the buffer
count, cell type and clock depth unchanged. Ran
`python3 -B scripts/harden.py ktc2 khx14` to check the effect after
routing. Global-route estimates cannot qualify a layout.

#### Memory activity and accounting

Ran the [macro checker](../verification/implementation/activity/RAM.md)
in the experiment workspace. The first test looked for stimulus files
beside the power summaries. The capture now takes distinct paths for
the two sets of stimuli and the power runs. The following release
commands passed with the 31c4024 program tree.

```sh
A=design/verification/implementation/activity
python3 -IB "$A/ram_trace.py" --reference spi/release --capture \
  activity/base02 activity/idle8 activity/v1 activity/idle8/work verify/ram01/release
python3 -IB "$A/ram_trace.py" --reference spi/release --replay --release
```

On the early KHX4 extraction ran `bash scripts/scenes.sh khx4 normal matched-peak`
and the corresponding wait job. Compared both event streams with the
RTL at every rising edge. These preliminary runs were kept out of the
final comparison. Ran `python3 -IB scripts/ram_predict.py` for the twelve
V10 RTL service cases. Replacing the CPU scratch loop by the eight-shift
wait loop reduced program reads from 9,228 to 3,580 and scratch accesses
from 2,308 to zero in the 46,144-clock matched window. Every PPE retained
the same access stream. With either CPU loop the tuned ordinary rear pair
needed 39,872 reads per engine, while V10 needed 17,280.

#### Consistency checks on the interrupted build

Ran `bash scripts/eh.sh history3 jhx1 jhx2 jhx3` in the experiment
workspace. The new extraction agreed with the saved capacitance, slew,
fanout, slack and failure sets. An early version of the history reviewer
expected identical isolation scripts for scripts that call different
repair stages. The current check reconstructs those exact extra calls
and requires identical RTL, merged configuration, plugin, incoming DEF,
shared plan files and active SDC. The original step-62 failures are
retained. KHX2 cleared the three original pins but added four diodes
to the five loads on wire15901/X. The fanout report leaves the slack
field blank for 9 against 8. The first history replay stopped on this
four-field line. The history4 parser accepts a missing field only with
an explicit fanout violation and an exact integer excess of one. It
records the failure with slack −1 and still reconciles all failing pins
against the flow. Repeated the three older runs with eleven monitored
drivers and verified all previous driver measurements and failure sets.
KHX3 left place14996/X at 0.343283 pF against 0.300 pF in the fast
library. Both runs stopped at step 62 and were excluded. Two terminal clients for KHX1 and KHX5 exited with signal 15
while the flow containers were still working. Preserved the partial
logs, followed `docker logs` and collected `docker wait` separately.
Only completed stages can contribute measurements.

Ran the archived 2+2 checks in the clean 31c4024 source and archive
directories with `python3 -IB verification/implementation/hosted.py`,
using `--release` with GDS [52942693763](https://github.com/HaibaraAIsuki/ttihp-verilog-template/actions/runs/52942693763)
and test [52942693815](https://github.com/HaibaraAIsuki/ttihp-verilog-template/actions/runs/52942693815).
The package, inputs and digests agreed. Both test suites had eight
successful cases. All ten prechecks passed. Of ten compared views,
five agreed byte for byte. The GDS, SPEF and three SDF files differed
only in timestamps. All 66 checked error counters were zero.

The launch measurement used `launch.py` on the peak traces followed by
`bash scripts/launch_batch.sh release75c launch1 strong release`.
At the typical corner, loading the tuned program used 10,744 clocks
and approximately 2.616 µJ after GO. The first delayed power runs
(`activity/delay03`) passed all 65,280 and 69,376 public samples, then
stopped when the VCD checker looked for a fixed identifier in the first
32 KiB. The timing wrapper declares the clock after thousands of internal
nets. The [new parser](../verification/implementation/activity/waveform.py)
checks the scope, timescale, signal name, width and uniqueness. Ran
`python3 -IB verification/implementation/activity/test_accounting.py`.
All seven tests passed. A 20-clock annotation-only control found
123,852 annotated pins and zero missing. It was excluded from power
comparisons.

Ran all four timed service cases in `activity/delay04`. For the two
repeated scratch cases the vectors and simulation logs matched exactly.
The VCDs matched after removing their date headers. Rechecked the resulting
estimates using `python3 -IB verification/audit.py --only release`.
At typical, the 205-word scratch measurements increased by 1.539% and
1.476% over zero-delay activity. In the same delayed model the
eight-shift control reduced those powers to 13.58503 and 13.53809 mW.

AI implemented the source changes, fixtures, scripts, documentation,
proof harnesses and physical experiments, operated the board, and
analyzed the results. The owner set the branch direction and requested
the comparisons. Independent technical review of the code, constraints,
formal assumptions, hardware and measurements remains pending.

### 2026-12-31 — B601 full75c hosted GDS trial

The owner requested a separate GitHub Actions build of [full75c](https://github.com/HaibaraAIsuki/ttihp-verilog-template/blob/31c4024ff537c6acdb2c0fb8d26d564d4a80f3fa/physical22/README.md) based on dfb5fd8fce32ade8bfa47c5986baa6f68d4ccb90. AI prepared the physical changes, compared the local evidence and assembled the branch. Independent human review and hosted results remain pending. This trial leaves RTL, tests, pin allocation and the official workflows unchanged.

The local run used `bash scripts/trialrun.sh full75c scripts/front70.py full75c t75c 64 --continue` and `CHECK_PAIR=1 bash scripts/assess2.sh full75c core` in the experiment workspace. Routing DRC, LVS, antenna and electrical errors were zero. All 10 local prechecks and 8 gate tests passed. The final DEF SHA-256 was `9d9575842430cd7d960d478c7b24de1881612dd15f1950f5d17327069494a577`.

Checked the 81 packaged project inputs against the run manifest before updating the offline comparison and notes. Ran `python3 -IB physical22/check.py runs/wokwi/final` on the local output, `sha256sum --quiet -c MANIFEST.sha256` and `sha256sum --quiet -c SHA256SUMS` on the staged tree. Confirm the hosted output independently before using the local figures for that build.

### 2026-12-27 — Main integration of 2+2 B601 from V9.3 ABC

The owner requested integration and a new hosted Tiny Tapeout GDS run. Baseline cc316b64d2b71048ace906a7afad8c0a56368976, [design and local results](B601.md), [physical plan](https://github.com/HaibaraAIsuki/ttihp-verilog-template/blob/31c4024ff537c6acdb2c0fb8d26d564d4a80f3fa/physical22/README.md). The prior 2+2 physical experiments included a coarse layout with off-grid hotspots, a fine layout with detours and slew/capacitance failures, and a further repair with 1.246 fF excess capacitance. The final two-driver correction passed the three electrical views. It remains sensitive to changes in parasitics. Use the actual hosted artifacts to evaluate reproducibility before treating any local margin as a hosted result.

Ran make -C test check-b601-image, make GATES=no and make GATES=yes in separate test directories, and python -m cocotb_tools.check_results results.xml for each simulation. Eight tests passed in RTL and on the local rfinal functional netlist, including b601_pair. The new case rejected 0, 1, 3 and 4 enhanced engines in separate controls. Both archived MAC pin digests matched in python3 -IB test/smoke.py. The controller handover test python3 -IB check.py passed the two campaigns on the integrated RTL. The archived TT tool generated the expected merged configuration. A private LibreLane replay of Project.Isolate reproduced the original calibrated DEF and ODB. The three incremental global route checks were legal. The final detailed route replay matched the prior final placement, database and gate netlist. Checked the reference with python3 -IB physical22/check.py on the local final folder.

AI implemented and tested the integration, prepared the local analysis and recorded risk boundaries. The owner selected the candidate. Independent technical review is pending. The original workflow files are retained. Hosted test, GDS, precheck, gate and viewer outcomes belong to the exact push run. No physical submission or silicon qualification is claimed.

> Historical planning record from 2 December 2026. For the merged design see [V9](V9.md), the [programming guide](Programming.md) and the [engine ISA](Engine.md).

## Initialization · 2026-12-02

Input snapshot and local Git state are recorded in [HANDOFF.md](../HANDOFF.md). Status is requirements and architecture planning.

| Environment inspected | Finding |
| --- | --- |
| Linux x86_64, default shell PATH | Git 2.43.0, VS Code 1.138.0, gh 2.45.0, Make 4.3, Python 3.12.3, Icarus/vvp 12.0, Verilator 5.020, GTKWave 3.3.116, Docker CLI 29.8.1. |
| Default Python | PyYAML 6.0.1 available. cocotb and LibreLane absent from this interpreter. |
| Existing OSS CAD Suite | In a subshell, source ~/opt/oss-cad-suite/environment. Version probes succeeded for Yosys 0.71+140, SBY v0.71-7-gb21f778, Boolector 3.2.4, Z3 4.15.5, Icarus 14.0 development and cocotb 2.1.0.dev0+41564633. The template CI pins cocotb 2.0.1. |
| Physical design tools | LibreLane, OpenROAD and KLayout were not found on the inspected paths. PDK and PDK_ROOT were unset; no local CMOS5L PDK was identified in the checked locations. Docker daemon and container contents were outside this check. |

## Checks executed on the imported template

| Check | Command or comparison | Observed outcome |
| --- | --- | --- |
| Template provenance | Compare imported tracked files against pinned upstream main | All four workflow files match byte for byte. Only the tile declaration differs across the upstream files. |
| Metadata | Parse info.yaml, check tile value, source paths and all 24 pin keys | Declares 8x4 and resolves the template source. Metadata for the actual design remains pending. |
| RTL elaboration | `iverilog -g2012 -tnull -s tb src/project.v test/tb.v` | Exit 0 using system Icarus 12.0. |
| Lint | `verilator --lint-only --top-module tt_um_example src/project.v` | Exit 0 using system Verilator 5.020. |
| Upstream RTL smoke test | In a temporary copy of src/ and test/, activate the suite and run the commands below from test/ | test.test_project passed, 1 run, 0 failures, 0 skips. It checked the sample adder with 20 + 30 = 50. The results checker exited 0. |

```bash
(
  source ~/opt/oss-cad-suite/environment
  cd test || exit 1
  make -B && "$(cocotb-config --python-bin)" -m cocotb_tools.check_results results.xml
)
```

The smoke test used the suite's bundled Icarus and cocotb. No software installation or system configuration change was needed.

## GitHub Actions template smoke test · 2026-12-02

[Run 46899169246](https://github.com/HaibaraAIsuki/ttihp-verilog-template/actions/runs/46899169246) tested [commit 2e0f7c5870c107a76abd4ba2bca550267c737f36](https://github.com/HaibaraAIsuki/ttihp-verilog-template/commit/2e0f7c5870c107a76abd4ba2bca550267c737f36) on `main`. AI assistance covered the dispatch, artifact inspection and this record. Owner review of the result is pending.

The baseline commit used `[skip ci]` to suppress automatic push workflows. The following commands dispatched only `test.yaml` and retrieved its evidence. A new dispatch on main will test the current branch tip. Use the linked run to inspect the tested revision.

```bash
gh api repos/HaibaraAIsuki/ttihp-verilog-template/actions/workflows/test.yaml/dispatches -f ref=main
gh run watch 46899169246 -R HaibaraAIsuki/ttihp-verilog-template --exit-status --interval 8
gh run download 46899169246 -R HaibaraAIsuki/ttihp-verilog-template -n test-results -D test/sim_build/github-46899169246
```

The job succeeded with Icarus 12.0 and cocotb 2.0.1. The log and downloaded XML agree on one pass, zero failures and zero skips. The sole assertion in `test.test_project` checks the sample adder output for 20 + 30. The simulation lasted 100,000 ns and reported seed 1796220533. The runner warned that the summary action targeted Node.js 20 and ran on Node.js 24. The summary and artifact upload both succeeded.

The remote 8x4 declaration was checked separately. The RTL, tests and workflows match the pinned upstream template. The test covers only the sample logic. GitHub lists 2027-03-02 as the expiry date for the [test-results artifact](https://github.com/HaibaraAIsuki/ttihp-verilog-template/actions/runs/46899169246/artifacts/15615156756). The downloaded files are in the ignored simulation build directory and may be removed by a clean.

| File | SHA-256 of downloaded file |
| --- | --- |
| results.xml | `826f3437d331685471df235b79058640e1d77057e855f838d3fe4ced9b71009b` |
| tb.fst | `6941623b0c8debd6da5f0edb719dfb32b67f35d6fd378aaea1e057b81d84cc07` |

## PPE-1 verification backlog

| Milestone | Evidence needed | Status |
| --- | --- | --- |
| ISA, PC and fetch | Compare retirement with an executable model. Prove PC/fetch bounds on fall-through, branch, invalid entry and partial load. | Planned |
| Reset, switching and GPIO | Start from unconstrained volatile state. Prove safe drive enables, masked updates, open-drain behavior, safe handover and exclusion of fetch during incomplete load. Cover a reachable load/run/switch path. | Planned |
| Timer | Prove cycle count, expiry pulse and reset/cancel priority for zero, one and maximum count once semantics are selected. | Planned |
| Protocol RTL tests | Peer models and constrained-random stimulus with seeds for jitter, stalls, NACK, reset mid-transfer and other role-specific errors. | Planned |
| Synthesis and physical closure | IHP mapped area and macro footprint, TT placement/routing and timing reports, gate-level simulation, GDS and precheck artifacts from the same revision. | Planned |

There is no PPE-1 RTL, assembler or protocol program at handoff. No PPE-1 simulation, proof, synthesis, gate-level test, GDS or precheck result is available.

## First phase deliverables

- [ ] Define role, rate, pins, electrical dependencies and acceptance trace for each candidate protocol.
- [ ] Count bytes and worst-case cycles for transmit, reactive sampling, timeout and handover paths. Compare single-image reload time with resident-image switching.
- [ ] Compare actual CMOS5L memory candidates with a small register-store baseline. List required physical/timing views and clock margins before sizing the core.
- [ ] Review the architectural and ISA options with the owner and record resolutions in DECISIONS.md.
- [ ] After review, exercise a minimal loader-to-pin path against a reference trace; add the first reset, bounds and GPIO properties. Record results with assumptions and revision.

### 2026-12-14 — V9.2 local candidate

Baseline 4368b78 returned flags 0xC on the three-nibble-short frame at both speeds. AI assisted with RX alignment, public-pin regression and documentation. In a clean copy of src and test, ran make in test followed by python -m cocotb_tools.check_results results.xml with Icarus Verilog 12.0 and cocotb 2.1.0. All seven RTL tests passed, including the 141-nibble frame at both rates. Hosted implementation, board results and human release review are separate checks.

### 2026-12-14 — V9.2 cable test and physical iteration

On 28da026, two complete sessions on a Raspberry Pi 4B and an ACZ702 PL port matched 20,480 sequential replies and 124 burst replies per speed. The FPGA used the candidate top with portable RAM, a separate four-bank lab host and an RGMII adapter with no prefix restoration. At 10 Mbit/s all 20,480 sequential requests had a reduced prefix. A minimum frame gave 141 nibbles at both the adapter input and the host. At 100 Mbit/s the corresponding count was 144. A one-bit corruption after PHY reception produced flag 0x4 and suppressed the reply. Each subsequent valid frame passed. These finite measurements used the lab partner and do not qualify silicon or saturated throughput.

An additional reverse-order session stopped when a multi-register counter read crossed a frame boundary. A controlled extra frame reproduced the mixed count at both speeds. The Pi now checks the frame counters bracketing each read and retries unstable reads at most three times. The two complete sessions exclude that partial run. The lab bitstream and DUT were unchanged.

A local extracted run on 28da026 stopped on one fanout violation in all three corners. Four antenna diodes added to the five functional loads of CRC polynomial bit 11 exceeded the eight-load limit. The implementation step now isolates a remote group of three or four sinks when a register branch crosses a vertical gap of at least 200 µm and meets the load and cell checks. The plan added one buffer. No RTL, test or signoff limits changed. Physical and official results must be checked against the new commit.

### 2026-12-18 — V9.2 setup study

The main branch was fast-forwarded to the previously validated 3c671b4. The timing work is confined to codex/ppe1-v9.2-setup. The baseline was +0.963682 ns worst setup and +0.104905 ns worst hold at a 20 ns clock period.

Local trials resumed from the same placement before the first changed repair step. A 2.6 ns global-routing setup repair target produced the original DEF. A 3.2 ns target gave +1.608 ns extracted setup. At 3.8 ns the first implementation reached +2.207 ns with two fanout violations. A separate trial tightening the earlier placement target to 3.3 ns failed hold. Those trials were rejected.

The selected trial retained the original placement target. It used a 3.8 ns global-routing repair target plus placement of 23 existing buffers on ten output chains. The buffer move alone preserved the post-isolation netlist. Local routed results were +2.417393 ns worst setup, +0.088105 ns worst hold and 523,897 µm² of standard cells. The electrical checks passed. A Yosys SAT comparison against the V9.2 routed design found equal digital functions for the top outputs and every input of 3,023 flip-flops and six SRAMs, given identical inputs and arbitrary shared state outputs. A negative control forcing a pad enable low failed as intended. Timing, analog behavior and internal SRAM behavior are outside that Boolean comparison. The branch push runs a fresh full flow. Use the GitHub checks for the exact commit when assessing hosted results.

AI assisted with path analysis, physical experiments, verification scripts and this record. Owner review of the optimization is pending.

### 2026-12-27 — V9.3 A+B+C

Started a separate worktree from 8e3a8f66043337175d456f6d170028d4cef9f36b. Restored src/owned.v from 46ecc40a, src/ppe_engine.v from 03bda790 and src/mac.v from 45f7b94d. The V9.2 router and the original ARM/FIRE comparisons are preserved. The existing main interface and clock budgets remain unchanged. Reference input hashes follow the updated source. Digital golden observations are unchanged.

Run python3 -IB test/smoke.py, make -B in test, python -m cocotb_tools.check_results results.xml there, and [the ABC comparison suite](V93.md#verification). The branch and main builds should use the same tested Git object. AI prepared the RTL and tests. Hardware operation at a higher frequency requires independent evaluation.

The first functional run passed the two archived MAC traces, seven cocotb cases, launch checks, A+B+C suite and all five deliberate faults. The mailbox proof initially tried to execute the run directory because the shell exported ABC. Removing that variable restored the solver. The unmodified mailbox proof and covers passed. With seeds 930026 and 930027, the CPU comparison matched 624 MMIO transactions and 119,564 pin-edge samples. These checks cover digital behavior under the stated assumptions.
