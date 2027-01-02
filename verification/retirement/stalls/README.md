# Controller safety through arbitrary memory stalls

This supplement uses the actual V10 PicoRV32 RTL and the [dispatch
contract](../README.md). It checks safety even if a responder never
acknowledges, pulses ready while idle, or changes read data on every edge.

From the project root, with Yosys, SBY and Boolector on the path, run

```sh
python3 -IB verification/retirement/stalls/run.py
python3 -IB verification/retirement/stalls/run.py --replay
python3 -IB verification/retirement/stalls/run.py --capture /tmp/ppe-stalls
```

The default rebuilds the proof inputs and verifies the [stored
record](../../../evidence/v10/retirement/stalls.json). Replay also runs the
five jobs and compares their results. Capture requires a fresh directory,
retains solver logs and counterexamples, and writes a new summary there.
The record includes tool versions, input and generated file digests,
assertion counts, the step reached for each cover, and the expected
failure for each mutation.

## Scope

* SBY proves 232 safety assertions by temporal induction at configured
  depth 8. The initial rising edge is in reset. Later reset, ready and
  data are free. The driver checks that the only assumptions in each
  generated model are that reset condition and SBY's single-clock
  lowering. There is no opcode filter, progress assumption or RAM
  consistency assumption.
* The generated model drops the registered-ready rule and the resulting
  ready assertions of the fixed-latency proof. It retains the remaining
  dispatch checks, including all 69 contract expressions with ready
  removed from the idle-port check. The [bridge](bridge.vh) decodes the
  next word independently while a data transfer stalls. It reuses the
  55 decode and immediate expressions from the contract in a separate
  scope. No signal drives the processor.
* A symbolically indexed physical register must keep its value from
  FENCE dispatch through the next launch, or from a rejected dispatch
  through the terminal trap. The observer also checks the actual write
  and next register value on aligned links, and no link on misalignment.
  An attempted halfword-only instruction target cannot generate a
  rounded look-ahead read or a registered request. An outstanding
  fall-through prefetch can finish. Data alignment is checked from the
  unrounded address.
* This is an unbounded safety proof for the configured single core. The
  [effect checks](../effect_check.vh) still use bounded time with the
  chip's acknowledgement rule. These results do not establish progress
  under indefinite stalls, a privileged ISA, or arbitrary source-code
  correctness.

## Reachability and controls

All 36 targets are reached within the 40-step cover bound. The 27 common
targets include legal and unsupported words. The [additional nine](covers.vh)
exercise seven consecutive blocked cycles before a cached FENCE or a
rejected word, on a taken branch, during a FENCE, and across a reset.
Other witnesses exercise a JAL to 0x1802, a JALR to 0x4052, a halfword
branch and a misaligned store. Covers and mutations are bounded.

| Deliberate edit in a disposable copy | First failing step | Observed failure |
| --- | ---: | --- |
| Restore the unconditional writeback path | 8 | FENCE requested a register write |
| Allow rounded target fetches | 6 | Misaligned look-ahead read |
| Clear the next FENCE decode during a data stall | 10 | The saved decoder disagreed with the acknowledged word |

Earlier induction attempts admitted states in which a pending store
looked like an instruction fetch, a cached decode carried a stale shift
flag, or a delayed branch selected a stale ALU result. The added
invariants prove cache identity and branch control from reset. These
properties are assertions throughout the induction.
