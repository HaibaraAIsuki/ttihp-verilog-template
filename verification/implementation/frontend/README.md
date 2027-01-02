# Checking the two RTL elaborations

The [production replay](../../v10/netlist/README.md) relates word
operators, gates and the routed netlist. Here the input to that check
gets a second reading of the same RTL. The comparison uses the native
production Yosys frontend and the Slang frontend from the recorded OSS
CAD Suite. They share downstream Yosys passes and ABC. This checks a
specific translation and cannot establish the correctness of the tools.

## State and observations

[The cut builder](cut.py) uses the exact `word.json` from production,
verified against the replay digest. It separately reads the eleven
sources from `info.yaml` using `read_slang`, flattens them, maps register
arrays and keeps all six SRAMs as black boxes. It requires an identical
macro type at each instance. No assumption about RAM contents, incoming
pin values or relationships among the six read buses is needed.

| At the combinational cut | Bits | Rule |
| --- | ---: | --- |
| Primary inputs and memory responses | 147 | One independent binary variable per bit |
| Rising-edge state | 3,095 | Exact one-to-one name and bit match |
| Falling-edge state | 24 | Same clock and edge on both sides |
| Asynchronous reset inputs | 2 | Match pin function, active-low polarity and reset value |
| Pad and SRAM outputs of the logic | 698 | All 24 public outputs and 674 SRAM terminal bits |

The native cut has 226 additional state bits, including the disabled
counters and interrupt state. Each must already be marked unused by
the [word-to-gate check](../../v10/netlist/word.py). Their current
values remain arbitrary. No comparison is made for their discarded
next-state functions. The other 3,119 next-state bits plus 700 boundary
and reset bits give **3,819** checks. The miter compares X masks and,
where known, the value as well. It separately requires both actual CPU
reset inputs to be known and equal to the release expression for every
assignment. Clock polarity matching makes this a one-step relation
at either edge. It does not model time through a combinational path.

### An incomplete case

The CPU memory-size case has three arms. The fourth binary value
can occur immediately after reset. Slang leaves 68 latch bits on the
two data buses and write strobe. The production layout contains no
corresponding latches. The [comparison](prove.ys) includes two modes
in the same universal check.

* Use the raw latch enables with 68 arbitrary old bits.
* Use the data input at sizes 0, 1 and 2. Use those arbitrary old bits
  at size 3, as for retention in simulation.

The logic also checks all raw enables without any state restriction.
The enables must be high for sizes 0 through 2 and X for size 3.
The top-level safety proof, synthesis replay and gate-level reset
checks have separate obligations.

### Why the CPU state matters

An unrestricted miter found two discrepancies in the handling of
incomplete and parallel cases. The [assignments](witnesses.json)
are packed least significant bit first as 3,492 primary and native
state inputs followed by 68 old values. Replaying them in both modes
must reproduce the exact differing next-state bits. After the FENCE and
target fixes, 27 positions in the native input vector moved. Matching
every sorted signal name and bit index gave a bijection on all 3,492
positions. Both original assignments round-tripped exactly through this
permutation. The latch positions were unchanged. The required differences
are now bits 1,481 and 1,564 for trap and shift, and 1,566 and 1,567 for the
absent load. The driver also checks the names at those positions.

| Assignment | Difference |
| --- | --- |
| Trap and shift simultaneously active | X masks on instruction and data requests |
| Load issue without any load instruction | Two memory size bits |

[The same predicate](invariant.svh) appears in the miter and in a
[CPU observer](observe.svh) inserted into a disposable source copy.
The first sampled CPU reset must be asserted. Every future reset, memory
response, stall and instruction is free. ABC PDR proves the predicate
after that first edge under each elaboration. The miter requires
agreement for **all** current states during CPU reset, including the
first reset, and on the proved domain when released. This is consistent
with the top-level requirement for an initial deselected rising edge.

Both parsers also check the selected load result when consumed.
Thirteen covers per parser reach every choice of load, store, shift
and result type, plus the unused width code. Requiring the instruction
request to stay low throughout a load or the store decoder to remain
one-hot after issue produced real counterexamples. These stronger
claims are absent from the comparison.

## Reproduction

Run in the project root with Python 3.12 and the
[recorded tools](../../../evidence/v10/netlist/frontend.json).
The first command checks the archived bindings. The second regenerates
the Slang design and repeats the two unbounded CPU proofs and covers.
The third also reruns the full miter, including the two negative cases.
Use the fresh output of the production netlist check as `NET`.

```sh
F=verification/implementation/frontend/run.py
python3 -IB "$F"
python3 -IB "$F" --replay
python3 -IB "$F" --capture "$NET" /tmp/v10-frontend
```

The last command requires a new output directory. It retains the raw
Yosys, SymbiYosys and ABC logs, models and generated observations.
An inconclusive answer does not pass.
