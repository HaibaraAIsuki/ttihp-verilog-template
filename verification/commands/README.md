# Four simultaneous command decoders

The fast SPI image uses a latch for write-enable status. It should change on
a complete enable or disable command. An abort, a read or an unsupported
command must not change it. The following tests exercise the actual
[engine program](../../programs/v10/spi_fast.ppe), four independent
engines, the command and group logic and the shared router. All four
lanes are present in each query.

## Reproduce the queries

Use Yosys, btormc, btorsim and Icarus with the versions in the
[command record](../../evidence/v10/commands/summary.json). Run from
the project root with new output folders. One solver at a time is the
default. Use `--jobs 2` on a host with enough memory.

```sh
python3 -IB verification/commands/run.py /tmp/v10-commands
python3 -IB verification/commands/run.py /tmp/v10-prefixes --span
```

Adding `--review` regenerates the fixtures, checks model hashes and
solver logs and repeats the simulation checks. A review does not rerun
the search. The exact-bound queries have one bad predicate and no BTOR
constraints. The predicate requires the requested tick, low clock phase,
correct image, engine and router state, clear sticky failures and all
expected events. A wrong clock phase or missing final event fails the
predicate. Each solver step is half a reference clock.

## Contract

* **Start.** The cold query includes arbitrary old storage, reset,
  programming at the accepted MMIO boundary and group launch. It requires
  the [service predicate](../service/README.md), plus zero X and TX on
  all engines, at step 2,194. An independent watched image index checks
  all four memories. The [gate check](../initial/README.md) separately
  connects the fixed CPU loader to this state.
* **Inputs.** The 140-bit query chooses a separate 32-bit frame and a
  three-bit length selector for each master. The eight lengths are
  7, 8, 9, 16, 23, 24, 31 and 32. The [prefix extension](span.py)
  independently selects each length from 0 to 32 and permits completely
  inactive lanes. Code 0 asserts CS without a serial clock. Codes 33
  through 63 leave CS high. An extra query covers one whole idle clock.
  Feedback on the four output pads is free. There are no host writes
  or resets during a step.
* **Timing.** The peers use mode 0, MSB first, synchronous edges and
  sixteen lead clocks. Low/high durations are either 5/4 or 6/4 reference
  clocks. Each active peer releases CS six clocks after its last falling
  SCK edge. Each group spans 324 or 356 reference clocks respectively,
  including the return to idle. The maximum-length peer has fourteen
  remaining clocks after releasing CS.
* **Response.** The first eight bits are the opcode. Exactly eight clocks
  with 0x06 or 0x04 set X to 2 or 0. Other frames preserve X. Status 0x05
  returns the entry TX byte. READ 0x03 requires nine zero address bits
  and uses the next seven to index the independently loaded oracle.
  The observer checks the number, timing, direction and data of available
  response bits. It checks data at the nominal sample and one clock later,
  plus one clock earlier for 6/4. It also checks the drive window,
  data retention through release and release within six clocks after CS
  rises. There is no writable flash array in this demonstration.
* **Return.** X and TX start as eight independent unconstrained bytes in
  the positive step models. The driver inspects the compiled BTOR states to
  verify this. Each participating engine must preload TX from its resulting X.
  A non-participant retains both registers. Recovery to the same service
  state permits a new command with different payloads. The cold state has
  X = TX = 0, and the relation X = TX in {0, 2} is preserved from group
  to group. The step checks are finite. Induction on groups applies only to
  the indicated starts, timings and uninterrupted environment. The
  [board schedule checks](../service/README.md) are a separate READ suite.

## Counterexamples

The initial idle predicate required all four internal drive-value bits
to be zero. Aborting a READ after 31 bits can leave bit 3 high inside
the engine after the pad has already released. Both timing profiles
produce such witnesses. The corrected predicate allows that internal
bit to take either value at **both** entry and exit. All physical outputs
and enables must still recover to zero. The original packets are replayed
under both predicates. No silicon change was needed for this finding.

Requiring release after one clock and flipping bit 6 of the fourth
status response produce independent counterexamples. The prefix suite
also treats a 13-bit truncated frame with opcode 0x04 on PPE2 as if it
were a complete disable. The deliberately incorrect model expects a final
status of 0. The witness retains 2 in X and TX. The end-state mismatch
mask is 0100 and the response-error mask is 0000. The same input passes
with the correct rule. Each SAT witness must
pass btorsim and an independent Icarus replay with the corresponding
observable failure.
