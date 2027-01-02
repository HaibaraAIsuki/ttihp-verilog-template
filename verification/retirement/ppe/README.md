# V10 PPE encoding and fault checks

The V10 [wrapper](../../../src/owned.v) instantiates the same enhanced
[engine](../../../src/ppe_engine.v) for PPE0 through PPE3. The
[top](../../../src/tt_um_haibara_ppe1_cplus.v) sets N to four. These
unit checks exercise that implementation once in both profiles with
`PPE_PORTABLE_RAM`. The four-way interconnect, the controller and physical
memory timing are outside the unit check. The
[record](../../../evidence/v10/encoding-ppe/summary.json) pins the RTL,
assembler and test sources by SHA-256.

## Reproduce

Run from the project root. The first command uses Python alone. The next
two also require Icarus Verilog, Yosys, SBY and Boolector on the path.
The recorded versions appear in the summary.

```sh
python3 -IB verification/retirement/ppe/check.py
python3 -IB verification/retirement/ppe/check.py --replay
python3 -IB verification/retirement/ppe/check.py --capture /tmp/ppe-encoding
```

The default regenerates both maps and compares their digests, operand
counts, source hashes and expected job outcomes to the record. Replay
also reruns both simulations, the proof, all covers and the negative
control. Capture requires a fresh output directory and retains the maps,
logs, witnesses, modified copy and a new summary there. All inputs are
deterministic.

## Complete instruction map

The [driver](check.py) passes each combination of documented operands
to the actual [SDK](../../../sdk/assembler.py) encoders. It independently
calculates each expected word from the
[instruction reference](../../../docs/Engine.md) and
[register extensions](../../../docs/V9.md), checking for duplicate
encodings. This includes TXSIDE with lane 0, 1 or 2, both forms of SNAP,
FRESH, both queue directions and FOREVER. Only B601 admits GUARD, DISARM
and the two valid table requests. B601 code targets are limited to
0 through 127. A500 and A540 fault in both profiles.

| Profile | Words in SDK | Other words | Successful first edge | Fault on first edge |
| --- | ---: | ---: | ---: | ---: |
| V9 | 20,793 | 44,743 | 20,792 | 44,744 |
| B601 | 20,284 | 45,252 | 20,283 | 45,253 |

Each row covers 65,536 words. E000 is a valid FAIL instruction, so the
fault count includes one more than the number of words outside the SDK.
For B601, the latter includes upper-half code targets.

The [simulation](exhaust.sv) deposits a ready state at PC zero for each
word. It supplies matching pin samples, a nonzero count, available queues
and a valid link for the entire RET opcode family. This prevents a
missing link from hiding a reserved-bit decode error. It checks the
first edge for the expected fault, mailbox strobes and selected register
and queue effects. A passing LOOKUP means its request was accepted.
These 131,072 checks cover encoding space with prepared operands.
They do not demonstrate that each state follows from reset or that a
multicycle instruction completes. The separate
[engine reference](../../v10/top/refs/engine.vh) checks execution,
memory and window invariants from reset.

## Fault safety

The [formal monitor](forward_properties.vh) uses the existing RTL hook.
The [SBY tasks](check.sby) prove 11 assertions by temporal induction
with configured depth 3. The safety result is unbounded. There is no
environment assumption on reset, input, command, register, FIFO,
instruction or image content. The driver checks the two tool-generated
clock-lowering constraints in each SMT model.

* Entry to fault stops execution, suppresses completion and clears output
  enables, pending stop, guard and table operation. Previously driven lane
  data holds through the release edge.
* The faulting instruction cannot change result, RX, TX, X, Y, equality,
  count, staged data, lane configuration, saved return address, saved guard
  parameters, or the two RX bytes. Publication, snapshot, instruction-side
  queue transfers and RAM writes are suppressed. These data checks also
  apply while remaining faulted. Internal PC, elapsed time, synchronizer
  and speculative fetch state are outside the data stability claim.
* A simultaneous legal host push or pop is counted independently using
  pre-edge occupancy. For instance, an empty TX queue can time out on
  the edge that the host supplies its first byte. An RX pop remains
  possible during fault. The monitor checks the stored TX bytes, queue
  pointers and counts after these host effects.
* Image length, seal, CRC, window, saved link validity and profile are
  preserved except on an idle SEAL mismatch. The monitor checks the
  invalidation values in that case.

All eight bounded covers hit at solver step 2, including reserved A118
and 500B, A500, an invalid return PC during a guard hit, bad SEAL, invalid
command F, and both queue timeout overlaps. They are witnesses from an
unrestricted state. In a separate disposable copy, an illegal SAMPLE
inverts one RX bit on its fault edge. The checker requires a failure
of the data stability assertion at step 2 and a counterexample trace.
Only this negative control has a FAIL status in the recorded jobs.

## SEAL after reset

The [directed simulation](seal.sv) uses only reset and engine commands
to set up a 256-word B601 image with a JUMP to itself at word zero,
255 END words and CRC 755D. A mismatched SEAL while running causes a
command fault. The seal, profile and image survive. A second SEAL while
faulted has no effect. PARK then START successfully restarts the image.
The same mismatch while idle and free of faults invalidates the image
and profile. A later PARK clears the fault but START now fails.

The engine port receives a four-bit command and a 16-bit argument. The
controller wrapper forwards bits 19 through 0. Software must zero the
unused upper 12 bits per the [programming guide](../../../docs/Programming.md).
The PPE instruction checks make no claim that the wrapper rejects a
write with nonzero upper bits.

Codex prepared and ran this supplemental check. Human review is pending.
