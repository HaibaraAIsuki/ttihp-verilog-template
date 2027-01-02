# From an arbitrary digital power-up to four waiting engines

This check connects the deployed loader, routed gates and
[command contract](../commands/README.md). It also verifies what the CPU
can do while the engines work. The [netlist proof](../v10/netlist/README.md)
and [SRAM checks](../v10/mem) establish separate obligations.

## Reproduce

From the repository root, use Python 3.12 with assertions enabled. The
second command also needs a C++17 compiler, Z3 and Yices with yices-sat.
It regenerates and solves the induction queries. No PDK, board or
synthesis run is needed for this replay.

```sh
python3 -IB verification/initial/review.py
python3 -IB verification/initial/review.py --replay
```

[The archive](../../evidence/v10/initial) contains the input vectors,
flattened circuit evaluation plan, signal indices, recurring state sets,
tool identifiers and query digests. The compact replay trusts the circuit
extraction and association of logical fields with gate outputs. To
recreate those steps, prepare a fresh clean hardening directory `P`,
the [netlist replay](../v10/netlist/README.md) output `N`, the public
monitor and common-input [propagation fixtures](../propagation/README.md)
`M` and `C`, and both sets of [activity
fixtures](../implementation/README.md) in `A` and `W`. Use paths to
folders containing vectors.hex for M and C. For A and W use the parent
of the mode-profile folders. Use a new output directory.

```sh
python3 -IB verification/initial/run.py "$P" "$N" "$M" "$C" "$A" "$W" /tmp/v10-state
```

## Initial-state coverage

[The compiler](build.py) checks the DEF and netlist identity, observation
count, truth tables, acyclic data logic, clock trees and every sequential
pin class. A cell input can denote a singleton 0, a singleton 1 or the
entire binary set. For each tuple of sets, the table holds the union of
outputs over the Cartesian product of those sets. Dropping correlations
can give inconclusive answers. An observed bit with two possible values
fails the check even if the expected answer is one of them.

At the first sample and on each deselection, the [evaluator](machine.cpp)
forgets all 3,088 flip-flops, 128 memory output bits and 65,536 stored
bits. The two asynchronous release stages then obey the selected reset.
It models synchronous, masked, registered memory, including output
retention while disabled. A partial address ranges over all matching
words. A possible write to several addresses retains each old value as
an alternative. All six banks have known access controls and active
addresses in the successful finite checks.

A vector supplies the shared enable/reset level, UI, pad data and
expected 24 public output bits. The update order is rising state,
external pin change, falling output state and settled sample. For the
first sample, power is deselected. The 12-boot monitor uses the prescribed
pin data. The common trace and all 12 power traces leave UIO[7:4] free at
every sample. The monitor has 176,792 samples and the common run 130,327.
All 14 traces together check 27,309,576 bits in 1,137,899 sampled cycles.
The universal quantifier concerns old state and the stated free inputs
for these finite traces. It does not cover every possible boot stream.

Omitting the program write at word zero leaves output bit 20 unresolved
at sample 8,216. Releasing all four upper input bits on the directed
monitor leaves bit 11 unresolved at 39,017. That test requires a
particular guard stimulus. These two controls check sensitivity to the
image and environment.

## Where the induction starts

[The gate-to-RTL association](bridge.py) recovers the physical Q pins
from the primitive and emitted synthesis representations. It allows
inserted buffers to change net names. Two exceptional implementation
bits are outside the required boundary. The independent netlist checks
deal with their representations.

For both four-engine programs, sample 8,209 has GO set. The normal
execution uses 2,819 CPU requests through launch, including 1,070 ordered
MMIO transactions. Their digest must match the [launch
measurements](../../evidence/v10/frontend/cycles.csv). All four engines
start together at 18,126. At 18,157 the monitor tests 147 named fields
covering 629 distinct source bits, both status bytes on every engine
and all 16,384 private memory bits. This is the same idle condition as
the cold command query at half-step 2,194. Those step numbers refer to
different time origins. The RTL query loads directly at the accepted
command boundary. The gate replay starts at the public pins.

## After launch

Both arguments require uninterrupted selection, a valid reference
clock, digital memory semantics and the exact program. External data and
private engine output words are arbitrary during loop induction.

* **Scratch test.** Starting with the physical state at sample 18,126,
  [stress.py](stress.py) checks a 43-clock prefix, then induction at the
  request for the instruction at 0x6a0. A decision diagram retains all 32
  bits of the iteration number j, including wraparound. Other state bits
  can be widened to the full binary set. Every 40 clocks the CPU fetches
  eight instructions. It stores j at 0x1000 + 4 × (j AND 511) at offset
  21, reads it back at offset 28 and returns to the boundary with j+1
  modulo 2³². The full data mask, address and last write justify the
  read response. Earlier scratch contents are immaterial. All other
  writes, MMIO, trap and engine command hits are excluded.
* **Independent binary check.** [sat.py](sat.py) takes only binary cell
  table entries, unrolls both edges, builds a Boolean circuit and sends
  its failure query to Z3 and Yices. The prefix's 2,754 predicates
  simplify to true before solving. The step has 2,677 predicates. A
  saturated increment instead of a wrapping increment gives a satisfiable
  failure with j = 0xffffffff. Corrupting bit zero on the first scratch
  read changes the expected issue schedule at offset 35.
* **Wait loop.** From sample 18,157 the optional [wait
  firmware](../../programs/v10/wait.S) reaches a recurring abstract state
  after 12 clocks. The period is 116 clocks. [An independent
  checker](period.py) evaluates the entire combinational network before
  each edge and checks inclusion of all successors in the next recorded
  set. It checks 3,120 retained bits on 128 cycles. Every possible
  request is a program read. The CPU remains live and cannot write the
  program or send an engine command. Applying this stricter property to
  the scratch firmware fails immediately on the scratch address.

The arguments share the characterized library tables and pin extraction.
Neither loop result establishes a termination or safety theorem for
unrelated firmware. An actual clock disturbance, a memory timing failure
or a power transition is outside this ideal-edge model.
