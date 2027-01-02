# Recovery after arbitrary serial pin activity

A peer might abort during either phase of a bit or violate the expected
clock calendar. This check asks when the chip stops driving and when it
can accept another command. [The command suite](../commands/README.md)
separately checks the decoded values on specified schedules.

## Reproduce

Use a fresh directory. The first command invokes Yosys, SBY, Boolector
and Icarus. The second reviews the archived record with Python and
repeats its short Icarus simulations. Omit `--replay` for a Python-only
check. Use `--review` with a completed run directory to repeat the
integrity checks on solver models and witnesses.

```sh
python3 -IB verification/recovery/run.py /tmp/ppe-recovery
python3 -IB verification/recovery/run.py --replay
```

## Interface and guarantees

[The builder](build.py) starts from exactly the entry predicate of the
peak and reserve four-master command queries. It removes the harness
timer and peer generators. The proof requires the 99-word dense program,
128-entry valid table, granted lease, recorded pin map, live chip and no
host commands. Each engine has arbitrary X and TX bytes and either value
of the inactive internal data bit. All twelve external CS, SCK and MOSI
inputs may vary independently at each solver step. The upper four pad
inputs do not affect this program. There are no SMT assumptions. One
step is half of an ideal reference period. The [gate loop checks](../initial/README.md)
supply evidence for the no-command condition for the specific firmware.

Number each observation at a rising edge just before updating the state.
The output register last changed on the preceding falling edge. The
following results hold indefinitely under the conditions above.

* If the peer's active-low CS is high at sample k, its pad is released at
  k+4. This implication holds even for a single high sample. With CS kept
  high, applying it at every sample excludes reassertion. The direction
  has changed by the falling edge immediately before k+4. A transition
  between the previous and current rising edges can add up to one
  sampling period. These are digital bounds, with no analogue delay or
  metastability model.
* Data is retained at the transition from driven to released. Two
  consecutive high CS samples imply that the data register at the pad
  is also cleared by k+5. The other four UIO drivers and the dedicated
  outputs remain quiet.
* Fourteen consecutive idle samples on **all** peers, meaning
  CS high, SCK low and MOSI low on each lane, restore the command
  boundary. The observed pins are then zero, the engines are at slot 3,
  and the next transaction can use the same contract. No image write,
  engine fault, unexpected halt, publication or ownership change occurs.
* X can change only to 2 at slot 31 or to 0 at slot 33. When an engine
  leaves slot 3 and returns, its TX register again holds X.
  This is a control-flow property. A malformed frame is free to select
  a path that changes X. Decoding or retaining any particular command
  still requires the framing and timings in the command contract.

## Why the proof converges

[The inductive predicate](engine.vh) checks the registered instruction
against the loaded ROM and the current program counter except on a table
return. It checks legal lookup return slots, the guard state and target,
nonzero loop counters where needed, the permitted drive states and both
input sampling stages. Each term is an assertion on the actual
transition, including the X write at the two literal slots.

The two samples needed to synchronize idle inputs leave at most twelve
clocks on the longest disarmed latch path. The budget function bounds
the remaining distance to slot 3 once both sampled stages are idle.
The proof checks the sum of elapsed idle clocks and this budget, with
explicitly widened arithmetic. It does not assume that execution
follows the proposed budget. The [monitor](monitor.vh) also checks
phase alignment between the engines and the falling-edge router.

The [record](../../evidence/v10/recovery/summary.json) contains 12
assertions proved by k-induction at depth 6. The depth here counts
half-steps. The base establishes the stronger predicate, including the
countdown invariant. Induction extends it beyond the proof depth.
Separate cover searches use up to 120 half-steps. They exhibit all four
engines still driving after three high samples, the boundary still
unready after thirteen idle samples, and all four high data values
retained with OE off on release. Each witness refutes a stronger
requirement. [The independent replay](replay.py) decodes pin choices,
X, TX and retained data from the Yosys witnesses. It supplies 16 extra
idle clocks and checks the observations again in Icarus. The traces
record three hexadecimal digits per rising sample, in order the upper
OE nibble, upper data nibble and readiness flag. These witnesses are
deliberately arbitrary digital inputs, outside the ordinary performance
calendar.

## Independent PDR check

```sh
python3 -IB verification/recovery/direct.py /tmp/ppe-direct
python3 -IB verification/recovery/direct.py /tmp/ppe-direct --review
python3 -IB verification/recovery/direct.py
```

The first invocation builds the model and runs ABC PDR through SBY.
The second checks the run including the AIG, mapping and proof log.
The last checks the [record](../../evidence/v10/recovery/direct.json)
with Python. The [direct harness](direct.py) uses the same active image
and starting boundary. It removes controller state hints, the budget
and the cover observer. Only the idle pattern, select history, output
history and original boundary predicate are needed. Twelve symbolic
pin bits remain and there are zero assumption clauses. The proof
covers active and fault status, control state, write and publication
inactivity, route ownership, data retention, OE and data release,
and idle recovery. The status-byte write restrictions in the first
proof remain separate. PDR converged on all eight assertions. Frame
numbers describe the solver search and impose no time limit on service.
