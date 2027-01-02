# Independent SPI duty choices at 5 MHz

The [command proof](../commands/README.md) permits four different frames
and lengths. This extension also varies **each rising SCK edge** while
keeping falling edges ten 50 MHz clocks apart. In each active bit slot
a peer independently chooses low/high durations of 5/5 or 6/4 clocks.
Consequently even neighboring bits on one lane can have different
sample timing. This is a synchronous digital test on the loaded fast
target. It does not cover analog jitter, metastability or other programs.

## Boundary and observation

The [generator](build.py) starts from the all-prefix 6/4 case. The initial
state, cold-start argument, error monitors, allowed status registers and
return contract stay the same. There are 280 free time-invariant bits in
the packet bus, three fields for each master.

| Field | Bits per lane | Meaning |
| --- | ---: | --- |
| Frame | 32 | Independent MSB-first payload including opcode |
| Length | 6 | 0 through 32 bits or absent for codes 33 through 63 |
| Rising edge | 32 | Bit j selects the duration of the low phase of bit j |

There are no constraints on the bus. The environment still supplies
16 lead clocks, six additional clocks before CS rises and enough idle
clocks to reach the 356-clock group boundary. Feedback on released pins
is free. There is no concurrent reset or host traffic. The four X and
four TX bytes are free at entry. Each must have its specified value at
the next boundary. The per-lane counters check clock position, sent bits
and response sample count. The response comparisons cover clock 5 up to
and including the clock after the nominal sample. For a 5/5 slot these
are offsets 5 and 6. For 6/4 they are 5, 6 and 7. Slot offsets start at
one. Data must be driven and correct on every required observation.

The only assertion is queried at half-step 712. It checks the final
tick and phase as well as the command boundary and sticky failures.
An uninitialized free state remains symbolic. The result is a finite
step check. It composes with the cold and idle checks only at that same
boundary. The fixed-period result alone says nothing about moving
falling edges inside a frame.

## Independent checks

* **BTOR2 and SAT.** Rebuild the two models from source, verify one bad
  predicate, zero constraints, the packet register and the independent
  initial bytes. Run btormc at the exact bound. Check the negative
  witness with btorsim.
* **Decision diagrams.** The [C++ checker](symbolic.cpp) reads the
  same flattened transition systems. It assigns separate Boolean
  variables to the packet bits, initial values, time-varying inputs
  and states without next equations. It uses ordered reduced binary
  decision diagrams for logic, arithmetic and muxes. Only state words
  survive an edge. Every next equation is evaluated with the old state
  before any next value is installed. For the 712 transitions it follows
  all next and initialization dependencies. At the terminal frame it
  follows the bad predicate. The checker rejects unrecognized operators
  and tests the symbolic primitives over all input assignments at widths
  1 to 4 before analyzing a model.
* **Negative control.** On just the first PPE2 READ response bit in
  a 5/5 slot, demand one extra sample at offset 4. The normal failure
  function must reduce to false. In the changed model the complete
  failure set must equal the condition below, even for arbitrary values
  of the other three frames. This compares Boolean functions, beyond
  checking that a single counterexample exists.
* **Pin replay.** [Independent decoding](pins.py) reads an additional
  Icarus observer on the actual pin, output and enable signals. It
  reconstructs CS, MOSI, every rising edge, the status/READ payload,
  release and the saved early observation. It repeats the same failing
  packet with the original sample schedule. The pin sequence and
  payload of that replay must be identical and the sticky failure clear.

```text
25 <= PPE2.length <= 32
and PPE2.frame[31:15] == 0x00600
and PPE2.late[24] == 0
```

The checker is specific to the Yosys model shape and these two cases.
It is an independent implementation of the symbolic evaluation, with
the same RTL elaboration and observation logic. It is not a general
BTOR2 verifier or a separate proof of the frontend translation.

## Reproduce

Use the [recorded tool versions](../../evidence/v10/commands/cadence.json).
The first command checks the record, regenerates the exact BTOR2 files,
runs the symbolic checks and replays the packets in Icarus. It does not
repeat the SAT search. The second command performs that search in a new
output folder. To review completed solver folders add `--review` to it.

```sh
python3 -IB verification/cadence/run.py --symbolic --replay
python3 -IB verification/cadence/run.py /tmp/v10-cadence
```

## Moving falling edges

The [variable-period extension](period.py) uses the same control bits
for a different schedule. A low phase lasts five or six clocks, followed
by **four** high clocks in either case. Each lane can therefore alternate
between nine- and ten-clock periods on any bit. The group is still 356
reference clocks. Shorter series have more idle time at the end.
The peer increments its period counter after the low and high phases.
The monitor separately constructs absolute times from a prefix sum of
the 32 duration choices. The response comparisons and READ abort rules
are unchanged.

The two variable-period cases are solved by evaluating the entire
bounded transition system with the decision diagram checker. The
[record](../../evidence/v10/commands/period.json) identifies the models
and packet replays. The variable-period run makes no claim of a second
SAT search. Four schedules on each model are checked independently in
Icarus and btorsim. The input and previously unused state values in the
latter use seeds 76042 to 76045. Each test also requires rejection of
the opposite terminal result. The positive and deliberately faulty
observers must see the same physical pin trace.

```sh
python3 -IB verification/cadence/period.py --replay --symbolic
python3 -IB verification/cadence/period.py /tmp/v10-variable
```

### Combining the choices in one group

The [combined check](../../evidence/v10/commands/mixed.json) adds
128 independent duration bits. The first field chooses nine or ten
reference clocks. For a ten-clock bit the second field selects 5/5
or 6/4. A nine-clock bit is always 5/4. All three schedules may occur
within a single command. The packet now has **408 unconstrained binary
inputs**. One pair of assignments maps to the same nine-clock slot.
There are no illegal encodings to exclude.

The monitor computes absolute times from prefix sums of duration bits.
The peer advances a phase counter. The pin replay separately checks
the number of 5/4, 5/5 and 6/4 bits, the expected data at each active
sample and the released output between commands. The decision diagram
uses duration bits before rising-edge bits. For the early control
the last condition in the failure set becomes
`!(PPE2.duration[24] && PPE2.late[24])`. The other conditions are
unchanged. The solver checks equality with the entire failure set.
The upper bound, group boundary and synchronous timing assumptions
are the same as in the variable-period experiment above.

```sh
python3 -IB verification/cadence/period.py --mixed --replay --symbolic
python3 -IB verification/cadence/period.py --mixed /tmp/v10-mixed
```

### Verifying an exact-bound witness

The group assertion includes the final tick and clock phase, so earlier
frames need not satisfy it. A simulator that accepts an error at any
time would give an ambiguous result. The [terminal checker](terminal.py)
leaves the compiled transition system intact and replaces its one
property with a final-frame query. An independent counter initialized
to zero increments on every half-step. It has ten bits and cannot wrap
by 712. The simulator must accept the expected terminal polarity **and**
reject its converse on the same trace. For the constant-period case,
use the btormc witness for the deliberately early observation. Use a
concrete trace with seed 76042 and the alternating test packet for the
normal observation. These witness checks test individual executions.
Only the symbolic checks quantify over every packet.
