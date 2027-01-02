# V10 verification record

Use the [reproduction commands](../verification/v10/README.md), [input hashes](../evidence/v10/formal/inputs.sha256), [tool versions](../evidence/v10/formal/versions.txt) and [job list](../evidence/v10/formal/jobs.csv) together. These results apply to the V10 RTL and fixtures recorded with this branch. The [architecture comparison](V10.md) describes the intended change and the older [release](https://github.com/HaibaraAIsuki/ttihp-verilog-template/tree/31c4024ff537c6acdb2c0fb8d26d564d4a80f3fa).

## Proof scope

The [main run](../evidence/v10/formal/summary.json) has 56 jobs. Eighteen safety proofs passed by induction or PDR, twelve bounded checks passed and seventeen cover jobs reached 133 goals. Nine jobs deliberately break a property and must produce a counterexample. A FAIL in those nine rows is the expected evidence. Missing traces, an inconclusive solver result or ordinary failures stop the driver. The retirement, joint READ and implementation checks below use separate counts.

| Question | Evidence | Scope and limits |
| --- | --- | --- |
| Can the top violate its reset, loading, command, ownership, engine, memory-port or interface assertions? | [Top harness](../verification/v10/top), 1,030 assertions, k-induction with depth 12 | Unbounded safety for the encoded properties on an alternating ideal clock. The only top input assumption is a deselected first rising sample, meaning ena and rst_n are not both high. Pin inputs and later reset or deselection remain free. The solver step represents half a clock. |
| Does the first instruction response come from the accepted boot stream? | [Boot-to-read link](../verification/v10/link), induction depth 14 | Tracks an arbitrary image word, the program SRAM and the first instruction reply. A CRC check can reject a wrong image but does not authenticate firmware. |
| Does arbitrary old memory leak into accepted operations? | [Memory harnesses](../verification/v10/mem), induction depth 5 | Compare arbitrary watched words, byte masks and registered responses. Separate checks use portable RAM and vendor digital models. SRAM analog timing and behavior under out-of-spec power remain external requirements. |
| Are all four mailboxes and launch controls consistent? | [Mailbox and launch](../v9/formal), [top glue](../verification/v10/top/glue.vh) | Writer visibility, simultaneous snapshots, unread state for all reader/writer pairs, invalidation, grouping and command targeting. A reader sees pre-edge data on a simultaneous operation. |
| Can a programmed engine always finish? | [Progress checks](../verification/v10/progress) | The rank decreases except for backward or self redirects and indefinite blocked queue operations. An inductive one-word self-loop example remains running. Termination of arbitrary firmware would be false. |
| What is covered in the MAC? | [Receiver checks](../verification/v10/rx) | Port-driven receiver and framing invariants, checksum checks and a bounded 296-step loop check. These do not establish general Ethernet interoperability or analog PHY tolerances. |

The proofs use observation wires and assertions in disposable copies. They do not initialize arbitrary payload storage to a convenient value. The top uses portable synchronous SRAM semantics. The [separate memory jobs](../verification/v10/mem/memory.sby) and gate tests establish specific checks against the vendor models. An RTL proof cannot predict metastability or clock disturbance. Deselecting discards architectural state. A fresh upload, seal and valid configuration are required.

### Cross-checking RTL elaboration

[Two independent readings of the RTL](../verification/implementation/frontend/README.md)
check the production word operators before the mapping and post-route
proofs. Both frontend runs prove the same CPU decode invariant by
PDR and reach thirteen covers. The combinational check compares the
3,119 common next-state bits, 698 boundary bits and two asynchronous
reset functions. It includes the unused memory size code with both
the original latch enables and arbitrary retained data. The
[record](../evidence/v10/netlist/frontend.json) links to the synthesis
capture. Two out-of-domain assignments reproduce the original X-mask
differences. The invariant is required after the initial CPU reset.
While reset is active the comparison accepts any current state.

### Defect regression and non-vacuity

The [edge tests](../verification/v10/edges) combine CPU programs, passive observations and bounded witnesses for the first five entries in the [defect table](V10.md#what-changed-after-the-counterexamples). The [retirement suite](../verification/retirement) extends coverage to FENCE and misaligned instruction requests. The group case starts with uninitialized storage. It writes each private image through the command boundary, arms the group and fires. The 1,050-step bounded job checks its final interval beginning at step 1,041. The [cover trace](../evidence/v10/formal/witness.csv) reaches step 1,048 with all lanes completing. The hit mask 0101 produces the drive selection 1010 in the preceding row. The separate table check uses depth 268, the mailbox check 42 and the pad check 62. These directed properties complement the unbounded invariants.

The [seven source mutations](../verification/v10/edges/mutations.py) restore or inject faults in the table, mailbox, pad, store, load, wide-mode and profile logic. The CPU and memory suites contribute two other negative controls. The [ordinary-mode relation](../verification/v10/edges/legacy.py) compares the revised ordinary and capable implementations on common state, outputs and memory controls. The [optimization comparison](../verification/v10/edges/equivalence.py) compares the corrected implementation against the optimized engine with the length-to-limit state relation. It checks reset and the next transition, including 225 state bits. Inactive memory addresses do not affect a disabled read. Neither relation requires the V10 chip to replicate an old bug.

The [assembled proof](../verification/v10/top/prepare.py) turns the
standalone input requirements on group start into assertions on the
actual controller. In all four [engines](../verification/v10/top/refs/engine.vh)
it establishes the length bound of 256, a nonempty image and PC at
or above the base while running, and the correspondence of the selected
or implicit window to the stored upper limit. It checks the saved
return address and active guard target, and requires the fast in-range
comparison to agree with the full check at run time. These conditions
justify the starting domain used in the optimization comparison.
An out-of-range sequential PC is allowed for the terminal fault check.

### CPU dispatch and effects

The CPU safety and progress proofs check misaligned requests and trap sequencing with the actual configured core. There are also bounded checks from short reset prefixes. [Retirement](../verification/retirement/README.md) extends the argument from an arbitrary-length dispatch history. Sixty-nine post-launch properties are established by induction. Six effect jobs then start with that same contract and check up to 23 steps, requiring a new retirement or trap by tick 14. They observe actual register storage and data requests, including faults and aliases. An instruction prefetch may still occur.

The CPU contract uses the registered acknowledgement supplied by this single-controller top. The individual effect checks require an uninterrupted interval and the supported instruction class. The [retirement results](../evidence/v10/retirement/summary.json) include 27 dispatch covers, 64 effect covers, 36 directed programs and a register-storage mutation. A separate [dispatch monitor](../verification/retirement/rejected.vh) classifies the entire complement of the configured instruction set and checks trapping and absence of data or register effects. This scope excludes optional interrupts and privileged operation.

The [arbitrary-stall proof](../verification/retirement/stalls/README.md) checks 232 safety properties by induction with only initial reset and the model clock constrained. Ready may remain low forever. This proves safety through stalls without assuming eventual progress. It reaches 36 bounded witnesses. Restoring the FENCE write, allowing a rounded target fetch or corrupting the cached decoder each produced a counterexample. The [encoding fixtures](../verification/retirement/encoding/README.md) use actual board observations for selected words.

The [PPE sweep](../verification/retirement/ppe/README.md) compares the assembler and an independent decoder with the shared enhanced engine in both profiles. It covers all 65,536 words per profile from controlled states. A separate induction checks 11 properties, with eight reachability witnesses and a deliberate invalid SAMPLE write. The sweep alone does not quantify over all histories of the four-engine system.

## Rates and sampling

The [phase sweep](../evidence/v10/frontend/spi-phases.json) uses the engine, router and a software peer, with transitions away from chip-clock edges. It covers two program variants and eight low/high combinations, 11,460 cases per combination. The fast program passes seven combinations. The old program misses the 80 ns high requirement in the directed READ path. Successful sampled separations are digital simulation observations. Pad delays, threshold variation, clock jitter and synchronizer uncertainty require separate budgets.

| Low / high at a 50 MHz reference | SPI clock | Fast program | Smallest sampled setup |
| --- | ---: | --- | ---: |
| 120 ns / 80 ns (6/4) | 5.000 MHz | 11,460 passed | 31 ns |
| 100 ns / 80 ns (5/4) | 5.556 MHz | 11,460 passed | 11 ns |
| 80 ns / 80 ns (4/4) | 6.250 MHz | 1,480 errors | No claim |

### One transaction and the next one

The [joint READ miter](../verification/quad/README.md) starts at the accepted MMIO word boundary. Four independent symbolic seven-bit addresses drive one simultaneous transaction per lane. The solver checked all 128⁴ address combinations for each of four fixed timings, including common and staggered leads. The obligations at half-steps 2,842, 2,888, 2,906 and 2,952 passed. Flipping the final data bit of the PPE3 oracle or sampling the peak schedule one cycle earlier gave a counterexample. The [six records](../evidence/v10/quad/summary.json) include independent simulation replays.

For [repeated service](../verification/service/README.md), the base case establishes the complete idle contract at half-step 2,194. A free index checks every programmed word in each of the four memories. Five finite step checks establish closure under an idle clock or any of four READ schedules. The conclusion for arbitrary sequences follows by induction over completed groups. The [fixture-specific runs](../evidence/v10/service/schedules.json) additionally check 16 measured schedules per tier × 2 speed tiers × 2 preamble lengths × 2 gap lengths. All 128 returned to the same boundary. The schedule includes the transition from one group to the next. All four addresses are free in each check.

Three deliberate errors verify that these checks can fail. Corrupting unused word 19 invalidates the cold image check. Removing twelve clocks from the recovery interval preserves all 32 data bits but leaves **all four engines unready** for the next command. Delaying the third fixture clock generator by one tick violates the independently checked calendar. The [base and closure record](../evidence/v10/service/summary.json) and fixture records include the witnesses. The argument covers the dense READ program and specified peer schedules. CPU instruction timing, boot transport, arbitrary pauses and asynchronous analog behavior require separate evidence.

### Mixed commands, aborts and recovery

The [four-master command model](../verification/commands/README.md) covers
enable, disable, status, READ and unsupported frames for the dense image.
A cold run at half-step 2,194 establishes all four X and TX bytes at zero.
The [step queries](../evidence/v10/commands/summary.json) use independent
32-bit frames, eight lengths per lane and arbitrary entry X and TX bytes.
All lanes can exercise different commands. The model requires the response
bits, drive and release window, observed edge counts, final status and
readiness for the next group to agree at half-steps 648 and 712. Each
step assumes synchronous mode 0, 16 lead clocks, 5/4 or 6/4 low/high
timing, six clocks between the final SCK fall and CS release, uninterrupted
selection of the chip and no concurrent reconfiguration.

An abort after 31 transmitted bits exposed a too-strong internal predicate.
The inactive data register can retain its high bit with no pad driven.
The first model failed at **both** rates. The revised step permits this bit
on entry as well as exit. All required data and enable values at the pins
are still checked. Both saved witnesses pass the corrected predicate.
An early-release requirement and a flipped status response both fail as
expected. The extra internal freedom has no effect on the owner's pad
release fix. The [RTL record audit](../verification/review.py) checks how
the predicate relates to the READ-only and cold boundaries.

The [prefix checks](../evidence/v10/commands/span.json) allow every
length from 0 through 32 or an inactive master on each lane. Each lane
has an independent 32-bit frame and six-bit selection. The joint queries
were unsatisfiable for the failure condition at the same two bounds. A
one-clock idle gap also preserves the boundary. The deliberately incorrect
13-bit disable rule failed on PPE2. In the witness X and TX stayed at 2,
as required for an interrupted command. The final-state mismatch mask was
0100. The pin-response error mask was zero. Replaying the same packet with
the correct model cleared both masks. The step and gap results compose
only at this boundary and with the stated peer schedule. Each such
query uses the same slot length and duty on all bits.

### Independent bit timing

The [duty and period extension](../verification/cadence/README.md)
retains the all-prefix model, X and TX entry states and group boundary.
The first two checks use 280 free packet bits. They encode a frame,
a six-bit length choice and 32 edge choices on each of four lanes.
The last row adds 128 independent period choices. The comparisons include each
sample from position five through one clock after the nominal point.

| Clock choices on each bit | Time between falling edges | Evidence at half-step 712 |
| --- | --- | --- |
| 5 low + 5 high or 6 low + 4 high | 10 clocks | [Duty record](../evidence/v10/commands/cadence.json) |
| 5 low + 4 high or 6 low + 4 high | 9 or 10 clocks | [Variable-period record](../evidence/v10/commands/period.json) |
| Any of 5/4, 5/5 and 6/4 | 9 or 10 clocks | [Combined record](../evidence/v10/commands/mixed.json) |

The second case permits switching between the two tested SPI speeds
independently on each lane. It uses absolute reference times from
prefix sums to check a separate running phase counter. The decision
diagram evaluation of the compiled transition system returns constant
false for any error at the specified bound. Both the simulator and the
symbolic check detect a deliberately premature sample. The complete
failure set is a valid READ prefix of at least 25 bits on PPE2 whose
first response bit uses a five-clock low phase. Neither alteration
changes the pins. Checks of the same packets with the normal observer
pass. The combined model allows all three timings even on adjacent bits.
These tests do not assert correctness for arbitrary clock stretching, an
arbitrary phase relative to the core clock or a disturbed analog input.

### Recovering from arbitrary input histories

After a malformed exchange, when is it safe to reuse the bus? The
[recovery check](../verification/recovery/README.md) allows all twelve
CS, SCK and MOSI inputs to vary independently. It uses the same configured
program and map as the command checks, a continuously selected chip,
ideal alternating clock edges and no further host commands. The pin
calendar and command harness timer have been removed.

| Event | Established consequence | Counterexample to an earlier or stronger requirement |
| --- | --- | --- |
| One lane samples its inactive CS at rising edge k | Its OE is off by the falling edge before sample k+4. Consecutive inactive samples also clear data by k+5. | All four lanes can still drive after three high samples, at half-step 83. |
| High push-pull data is released | OE falls without changing the data at that edge. | At half-step 85 all four data bits are high with all four enables already off. |
| All four peers hold CS high, SCK and MOSI low for fourteen rising samples | The service boundary is ready. X writes are limited to the two literal-load slots and TX is reloaded from X on returning to wait. | At half-step 111 thirteen idle samples have elapsed and readiness is false. |

Twelve [inductive assertions](../evidence/v10/recovery/summary.json)
use a six-half-step base and a checked instruction and countdown
invariant. The separate 120-half-step cover search yielded the three
witnesses above. Each was replayed with Icarus and sixteen additional
idle clocks. The idle interval covers two synchronization samples plus
up to twelve instruction clocks. Reset and deselection require a fresh
boot. These recovery guarantees do not imply correct command decoding
of arbitrary serial waveforms, nor do they specify a physical pad delay.

A [second proof](../evidence/v10/recovery/direct.json) drops the
instruction and countdown assertions. ABC PDR proved all eight remaining
properties, including the same per-lane release and global idle bounds.
The compiled model has twelve independent pin inputs and zero assumption
clauses. Both proofs start with the loaded image and configured route.

### Data and direction after READ

The [pin checker](../verification/implementation/activity/pins.py) decodes
the actual master signals on each service replay. It finds falling CS,
all 32 SCK rises, the opcode and the address, then checks the return byte
against the program table. It compares all driven cycles, including the
end of each transaction. The [results](../evidence/v10/propagation/service.json)
include every program and both speed tiers. Each run covers 128 groups,
4,096 sampled bits and one continuous output window on each participating
lane per group. The optional wait images preserve all sampled public
outputs, including the boot and launch intervals.

* At 5/4 the 205-word reference and matched V10 have identical OE and
  driven data across 46,144 service clocks. On 120 clocks only disabled
  data differs. V10 holds the old data for the release edge.
* At 6/4 the 50,240 service clocks have the same driven data wherever
  both implementations drive. After the last SCK fall, V10 releases
  after four reference clocks on every lane. The reference takes four
  on PPE0 and PPE1, five on PPE2 and PPE3. On all 128 extra clocks the
  latter pair holds the previous data, for 256 additional enabled lane
  clocks equally split between high and low. The delay is 20 ns at
  50 MHz. It occurs before CS rises in this test.
* Reusing the 118-word mixed program on both chips gives equal driven
  data and OE at both rates. Substituting the four-enhanced program
  changes edges even at the original clock ratios. The same nominal
  samples still pass. Compare the programs and schedules explicitly.

These measurements use the settled digital sample before the reference
rising edge. The gate activity harness also checks the replay vectors.
This is separate from abort timing, analogue turn-off delay and the
FPGA fixture's long-run counters.

## Raw commands and SDK clients

The [command regression](../verification/retirement/arguments/README.md)
tests 255 nonzero argument high bytes, a rejected pop with buffered
data, and 14,831 delayed-access controller cases. It covers all 4,096
FENCE ordering fields with selected register pairs. Four injected
errors distinguish correct decode from unintended register writes,
data accesses and queue changes.

The [SDK client](../verification/retirement/sdk/client.cpp) tests length
truncation, refusal during a stream lease, sticky rejection, stale
completion status, length mismatch and recovery. The [driver](../verification/retirement/sdk/check.py)
also builds the current SDK demo for both rates and verifies the MAC
traces against the archived peer. These are RTL simulations with
portable RAM. Firmware identity and timing are specific to each build.

## FPGA and digital tests

* [Directed comparisons](../verification/v10/board/README.md) used the reference and V10 RTL, 32 cases with nine runs per case per build, including eight seeded permutations (100403). All 288 records per build matched their respective RTL simulations byte for byte. Positive and negative programs distinguish trapping from an observable side effect.
* [Public outputs](../verification/v10/monitor/README.md) used twelve boots, 176,792 cycles, all 24 public outputs per cycle and 576 SPI observation points. Sixty-four readouts agreed. Injecting a one-bit discrepancy in the simulation tested the comparison path.
* [GPIO](../verification/v10/gpio/README.md) used independent clock generation by a Pi 4 and 24 observed contacts. On V10 the dense and compatibility runs each returned 32,804 valid bytes, with the domains 128/128/128/128 and 128/128/4/4 respectively. A staggered run returned 512 valid bytes. Clocking here was slow enough for the software host.
* [Synchronous throughput](../verification/v10/performance/README.md) used separate matched, expanded and reference FPGA builds. Decoding validated 151, 189 and 179 reports respectively. The checker compared 786,432, 655,360 and 655,360 recorded pad bytes and regenerated eight short RTL runs per build. Long transfers use counters and ordered signatures. The full stream of long-run individual samples was not archived. Overspeed and intentionally corrupted trials belong to the negative controls.
* [Tuned 2+2](../experiments/v10/control/README.md) ran the 205-word alternative with the same timing as V10. The checker validated 145 reports and 393,216 short-capture bytes. All 32 matched long-run reports were identical to V10. The 118-word reference remains available to distinguish a program and schedule gain from a hardware gain.
* [Post-launch wait firmware](../experiments/v10/wait/README.md) preserved
  both 128 MiB nominal throughput measurements. In 64 additional runs with
  rotated order, the two nominal settings gave identical 65,536-byte
  captures throughout. Both deliberate 6.25 MHz failures varied even
  with the same bitstream. Across the two expanded G1 builds, 155 of
  189 paired reports agreed byte for byte. The other 34 failed on
  both builds. The archive keeps their exact error counts and
  signatures, including the one-byte change on the 4/4 smoke test.
* The ACZ702 was programmed through volatile JTAG. The original unconfigured PL state, FTDI attachment, passive pin configuration, board and Pi boot identities were checked after the runs. The figures are measurements of these fixtures. There is no fabricated ASIC in this test.

The public RTL regression and functional gate regression exercise eleven cocotb cases. Use [the design README](../README.md#local-checks) for the broader protocol replay and [the implementation checks](../verification/v10/netlist/README.md) for the formal netlist boundaries. The [post-route screen](../verification/propagation/README.md) uses extracted propagation estimates. Its results are supplemental to extracted static timing, physical verification and the hosted Tiny Tapeout jobs.

## Review and responsibility

The branch is an engineering candidate. The owner set the four-enhanced direction and requested a preserved comparison. AI prepared code, programs, fixtures, proofs, layout experiments, analysis and this record. An independent human review of proof assumptions, board setup, timing constraints, the physical scripts and the proposed release remains outstanding. A passing result here does not authorize submission or manufacturing.
