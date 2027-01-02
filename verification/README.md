# PPE-1 verification

Start with the [proof scope](../docs/V10-verification.md), [RTL regression](v10/README.md),
[physical checks](implementation/README.md) and [netlist comparison](v10/netlist/README.md).

## Review a clean checkout

Use Python 3.12 and a C compiler. The default [audit](audit.py) verifies
the project manifest, decodes the board measurements and checks the
archived RTL and physical evidence and the [comparison
table](../evidence/v10/comparison.csv). Run the first command for this
review. The second adds gate state-set replay, CPU loop queries,
the two decode proofs, a second elaboration, SPI schedule checks and
[checked SDK clients](retirement/sdk/check.py) on the complete RTL.
It also needs Icarus, a C++17 compiler, Z3, Yices, Yosys with Slang,
SBY, ABC, Boolector, btorsim and the RV32I GNU C/C++ bare-metal tools. Use the versions recorded by the
[frontend comparison](implementation/frontend/README.md) and
[clock variation checks](cadence/README.md).

```sh
python3 -IB verification/audit.py
python3 -IB verification/audit.py --replay
```

Use `--only board` or `--only rtl` for one family. The archived records
are checked locally. Neither command hardens a chip, programs hardware,
or reruns the entire formal suite. Use the [implementation
guide](implementation/README.md) to reproduce the physical studies and
[check a GitHub Actions run](implementation/README.md#github-actions-identity-check).

## Service, commands and hardware records

The [service and scheduling checks](service/README.md) cover repeated
reads. The [command proofs](commands/README.md) address independent
commands and aborted frames. The [cadence extension](cadence/README.md)
varies the low and high durations at individual bit positions.
The [recovery proof](recovery/README.md)
allows arbitrary synchronous pin histories between service intervals.
The [physical-state experiment](initial/README.md)
uses the netlist capture to relate two actual loader programs to the
command boundary. The [wait firmware](../experiments/v10/wait/README.md)
can also be checked against the extra hardware records.

```sh
python3 -IB verification/review.py
python3 -IB verification/recovery/run.py --replay
python3 -IB verification/recovery/direct.py
python3 -IB verification/implementation/logic.py
python3 -IB verification/initial/review.py --replay
python3 -IB experiments/v10/wait/check.py --simulate
```

The first command verifies source digests, contract and result consistency
for the archived RTL proofs. It does not solve the original queries.
The recovery commands check two independent proofs and replay the three
witnesses with Icarus. The logic command checks the implementation proofs
and gate comparisons. The last two rerun the state and loop checks and
the wait-image smoke simulation. Use the linked guides for dependencies.
