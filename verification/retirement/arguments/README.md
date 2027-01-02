<!-- SPDX-License-Identifier: Apache-2.0 -->

# Raw command arguments and stalled controller decode

Run from the project root with Python 3.12 and Icarus Verilog on the path.

```sh
python3 -IB verification/retirement/arguments/check.py
```

The [driver](check.py) pins all three RTL files and the generated vector
file by SHA-256. It builds both tests and four deliberately incorrect
variants in a temporary directory using `iverilog -g2012 -DPPE_PORTABLE_RAM`
and `vvp -N`. An optional `--src` selects a separate copy of the same RTL.
The 2027-01-01 replay passed on Python 3.12.3 and Icarus 14.0
(`s20260301-1296-ga2f4a3ac1-dirty`).

## Engine command port

The [engine test](engine.sv) uses one enhanced engine in the base profile.
It drives reset, commands and pins. No internal state is deposited. Each
of the 255 nonzero argument high bytes is exercised with selected low
bytes. These are the 16 argument bits on the engine port. The top level
also ignores the upper 12 bits of an engine command store as described
in the [programming guide](../../../docs/Programming.md).

| Command | Observed behavior |
| --- | --- |
| CLEAR | Accepts the unused argument, including while running, and discards the image |
| CONFIG and DATA | Use the low byte despite the nonzero high byte |
| NOP and READ | Leave a running self-loop active with the staged TX byte intact |
| TXPUSH | Rejects a nonzero high byte even with both TX slots free |
| REQUEST, PARK and command F | Fault with the tested nonzero arguments |
| RXPOP | Rejects a nonzero high byte despite an available byte. The head, count and result survive |

A legal TXPUSH into an empty queue supplies TXGET. A valid REQUEST
concurrent with that TXGET posts a stop and the following CHECKPOINT
completes. An idle REQUEST leaves the stop bit clear. A second start
demonstrates the one-observation TXGET timeout on empty. SAMPLE and
RXPUT produce a real byte before the rejected RXPOP. A legal pop drains
it while the fault remains set. After PARK, a pop on empty faults.
These are raw command semantics. The
[complete instruction map](../ppe/README.md) covers the separate 16-bit
PPE program words.

## Controller words after a delayed access

The [controller test](controller.sv) uses the configured PicoRV32 RTL
without RVFI. It resets for each word, initializes x1 to 85 and x31 to
42, then issues either LW x0 or SW x1 at address 256. A deterministic
responder delays each acknowledgement by zero through four extra cycles.
The test requires all five delay classes on both data instructions.
It checks request stability, one data transfer with the expected
address, strobes and enabled store value, and exactly one candidate
fetch at PC 12.

Python seed 3310 produces 14,831 distinct candidates after deduplication.

* 12,277 FENCE words span all 4,096 combinations of fm, predecessor
  and successor. Each combination includes rd and rs1 both set to 1
  and both set to 31, plus a sampled pair. A following ADDI must see
  the original x1 and write 86. EBREAK traps at PC 20.
* 2,554 trapping words include ECALL, EBREAK, malformed SYSTEM words,
  all unimplemented primary opcodes, unsupported funct3 values for
  loads, stores, branches, JALR and memory ordering, and every illegal
  funct7 and funct3 pair for register ALU and immediate shift operations.
  These must trap at PC 12 without an additional write or data transfer.

The monitor checks nonzero-destination register writes in order, actual
x1 and x31 storage, trap PC and three further clocks in the terminal
state. A watchdog rejects a missing trap. This finite sample complements
the [arbitrary-stall safety proof](../stalls/README.md). It does not
establish progress under unbounded waits or cover the integrated bus.

## Sensitivity controls

| Deliberate edit in a temporary copy | Required failure |
| --- | --- |
| Ignore the TXPUSH high byte | Argument 015a fails to fault |
| Compare just the low RXPOP byte | Argument 0100 fails to fault |
| Restore the FENCE write | Unexpected writeback for word 0000808f |
| Decode reserved load funct3 3 as LB | Unexpected data request for word 00003003 |

A control passes only on simulation failure with its designated
diagnostic. Compilation errors, timeouts and unrelated failures cannot
satisfy it. Codex prepared and ran the checks. Human review is pending.
