# Controller dispatch and retirement

Run `bash verification/retirement/run.sh /tmp/ppe-retirement` in a checkout.
Use a new output directory. The driver checks all results, counts cover
goals and verifies the input digests. `JOBS=1` reduces concurrent solver
memory. The [summary](../../evidence/v10/retirement/summary.json) records
the expected failure separately.

## Composition

1. [observe.vh](observe.vh) records the address and word on each acknowledged
   instruction response. It consumes the latest response on an actual
   launch. A taken branch may discard a prefetch. A load or store can use
   the cached decode after data returns. The observer checks that the
   consumed response exists, belongs to the actual PC, and agrees with the
   decoder and debug interface. Illegal previous words are allowed.
2. [contract.py](contract.py) generates 69 properties of the first state
   after launch for supported words. These include all instruction flags,
   immediate fields that are used, fetch state, scoreboard inputs and the
   early JAL path. [dispatch.sby](dispatch.sby) proves those same properties
   by induction with a maximum depth of 12. Induction includes assertions
   about prefetch state, request lifetime, and which decoder state may
   survive a shift. No bound on the length of the preceding program is used.
3. [effect_check.vh](effect_check.vh) starts from any state satisfying the
   exact generated contract. The real register file is arbitrary. The
   observer samples operands and an arbitrary watched register from the
   physical array, including aliases and x0. It checks every data request,
   response, byte mask, enabled store bytes, load sign or zero extension,
   register write and watched value. A change to actual register storage
   cannot hide behind a correct-looking RVFI report. The instruction
   reference is shared with the [independent CPU model](../v10/cpu/cpu.sv).
4. Six bounded jobs split the supported domain into arithmetic, shifts,
   data accesses, aligned control flow, misdirected control flow, and
   upper-immediate/system/fence instructions. Each has depth 23. Tick 0
   is the first state after dispatch, when RVFI may still describe the
   previous instruction. A separate assertion requires the first new
   retirement or trap report by tick 14. A timeout cannot pass as an
   unfinished instruction. Normal completion requires the next launch
   at the expected PC, with a corresponding instruction response.
   Faults must trap without a register write or a data transaction.
   An instruction prefetch is permitted.

The induction and bounded jobs run on the same generated controller with
counters disabled. Neither forces a register value or replaces an ALU.
The 27 dispatch covers start at reset. They include 25 witnesses for
FENCE encodings and rejected instructions in [rejected.vh](rejected.vh). The other 64 are witnesses
from the post-launch contract, including both outcomes of every branch,
aliasing, signed shift by 31, PC wrap, misaligned data and taken control
transfers. The separate suite also reaches 51 goals from a reset prefix.
The negative control uses PicoRV32's TESTBUG_002 to flip one bit in the
actual register array. The driver requires the watched value assertion
to fail and a counterexample trace to exist. Thirty-six directed simulations
replay short binaries with the production core and no RVFI instrumentation.
These include seven jump cases, seven fences and 22 trapping words.

## Assumptions and scope

The dispatch proof assumes reset on the first rising edge. It permits
later resets. From the second edge the registered acknowledgement equals
the previous live request without an outstanding reply. The [top-level
observer](../v10/top/glue.vh) proves that relation for the single active
controller. Read data are arbitrary, including the next opcode. SBY also
lowers the single clock to a solver step. The effect jobs require reset to
stay released throughout their bounded interval. They inherit the
post-launch contract, legal class and aligned starting PC. They make no
assumption that a data or branch target will be aligned. The two control
jobs partition the *actual* reference destination by alignment, so an
untaken branch can encode a halfword-only alternative.

The effect jobs cover exactly the model predicates, including ECALL,
EBREAK and every FENCE matching (word & 0x707f) == 0x000f. At dispatch
an independent predicate covers the complement of the supported set.
Unsupported words, ECALL and EBREAK must trap without an architectural
write or data request. A FENCE must proceed without either effect.
The [stall suite](stalls/README.md) checks these obligations with ready
and data unconstrained after reset. The result covers
a dispatched instruction with an arbitrary preceding history and an
uninterrupted execution interval. Each effect check is bounded. This is
not a proof of a complete privileged ISA, of
self-modifying code coherence or of a particular application. Boot, reset
interruptions, memory contents and physical implementation have separate
checks. The trap terminal state requires reset and a new image.
