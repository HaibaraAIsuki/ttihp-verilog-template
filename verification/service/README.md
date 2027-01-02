# Consecutive READ groups

A single response can be correct while an engine is still unable to receive
the next command. This test establishes a common quiescent state, then
checks that complete transactions return to it. The four engine instances,
mailboxes, group logic, route selection and falling-edge registers are
present together. The proof concerns uninterrupted runs of the dense
[READ program](../../programs/v10/spi_fast.ppe) under the stated peer
schedules. It starts after the host has accepted each programming operation.
It does not assume successful completion of arbitrary host code.

## Reproduction

Run from the repository root with Python 3.12, Yosys, btormc, btorsim and
Icarus on PATH. Use fresh writable output directories. Adjust concurrency
to fit the available memory. The first command retains RAM arrays. The
second expands the fixed read-only contents after initialization.

```sh
python3 -IB verification/service/run.py /tmp/v10-service --jobs 2
python3 -IB verification/service/schedules.py /tmp/v10-schedules --jobs 4
```

Each driver also accepts `--review` for an existing output tree. This
regenerates each transition system, insists on byte identity, checks the
saved solver query and verdict and repeats simulation. A review reuses the
solver logs. Run without that switch to repeat the solver work.
[Base and closure records](../../evidence/v10/service/summary.json) and
[fixture schedules](../../evidence/v10/service/schedules.json) contain the
common state definition, inputs, model digests and per-case results.

## Argument

1. **Establish the invariant.** The [builder](build.py) extends the
   [cold-start experiment](../quad). Memory and pre-reset payloads are
   arbitrary. Deselect, acquire, program and fire the group. At half-step
   2,194 the four engines must be running, waiting at PC 3 with word 0xd203
   already in their registered SRAM outputs. Each must be sealed, using
   profile B601 with window [0, 98]. The queue counts, fault, terminal
   status, guard, table return, output enables and data must be clear.
   Synchronizers hold the idle inputs. The full route map, lease, selection
   mode, group control and rejection indicators are part of the invariant.
   A single independent symbolic byte index checks the stored 16-bit word
   in *all four* images against the expected payload. Universality of the
   index establishes the full contents of each memory. The index is unrelated
   to the four symbolic READ addresses.
2. **Take a step.** The same register dictionary generates both the initial
   assignments and final equality tests. Step cases load the already checked
   memory image. Unlisted state, including old shift registers, comparison
   results, unused data storage and inactive stream history, is free. The
   host issues no writes. There are no BTOR constraints. The observer checks
   the starting boundary, every output sample, faults, release, ownership
   and progress. The alternative steps in [run.py](run.py) are one idle
   clock and four complete READ shapes, each with independent seven-bit
   addresses and free pad feedback. See the [timing table](../quad/README.md).
   The peers assert select together and release each lane six clocks after
   its last falling SCK transition. Even the last lane has fourteen clocks
   left before the next group.
3. **Recover the invariant.** At the queried final half-step, the count
   and low clock phase must be correct, all requested observations complete,
   all sticky failure bits clear and the entire invariant true again. Each
   peer returns to idle. No append is allowed. A passing step can therefore
   be followed by any of the other passing steps, with freshly chosen
   addresses and arbitrary extra idle clocks. The argument is induction
   on the number of groups. The individual solver calls check finite
   intervals, each at one exact bound.

The source of truth is the machine-checked list of fields in the contract.
An accepted run covers any finite concatenation of the checked templates.
It does not establish the same inductive state after WREN, WRDI, STATUS,
interrupted transactions, another program, asynchronous master edges or
reset. Those cases need their own entry and closure checks.

## Matching the FPGA peer

[The schedule driver](schedules.py) decodes the two sets of sixteen
measured peak and reserve requests for V10. It checks the full and matched
recipe bytes agree. For every request it includes both possible values of
the extra initial low tick (group bit 7) and the extra idle tick (bit 16).
The 128 cases exercise four arbitrary addresses in parallel. The slowest
last SCK fall is followed by a common deselection nine clocks later. The
next group starts 43 or 44 clocks after that last fall.

The [parallel peer](lane.sv) uses the production test fixture's
`rate_lane` RTL with the expanded address range. Its source hash is checked
against the board archive. The four low seed fields are solved modulo 128
for the four symbolic addresses and arbitrary remaining group bits.
This overapproximates the common-seed fixture. The fractional increment
is zero for all 32 recipes. The selected states of the [board controller](../v10/performance/board.v)
are copied from START through GAP. COMMIT follows the continuation arm.
This excludes watchdog resets and the host's end-of-run reporting path.
The fixture runs alongside the independent peer. Its generated SCK, MOSI,
select, address, sample and done signals must agree. All four OE windows
must overlap. The [group calendar](peers.sv) checks return to START.
Physical I/O feedback, boot traffic and CPU load timing remain separate
[FPGA observations](../v10/performance/README.md).

The fixed images are constant memories after the load. In the expanded
models the driver checks that Yosys reduces all four write indicators to
zero and all four watched comparisons to one. In the RAM-array models it
requires a free, time-invariant eight-bit watch index. Both variants check
that the four addresses are a free 28-bit state and that the only BTOR
property is the unconditional final assertion.

## Negative controls

* Change bit 0 at word 19 during store, retaining the CRC input. The cold
  proof must fail on the image check even though all four engines reached
  the correct instruction.
* Remove twelve clocks from the end of a peak group. All 32 data samples
  still agree in the replay, yet all four engines fail the readiness test.
* Delay the third fixture clock generator by one reference tick. Its
  transaction now determines a later common deselection. The independent
  calendar must catch the mismatch.

Each counterexample is replayed with btorsim. Icarus also reruns the
first two with the decoded addresses and memory index. For the fixture
cases it uses a fixed four-address example on both sides of the table bank
boundary. These examples complement the two-state solver results.
