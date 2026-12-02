# Instruction-set design worksheet

**Candidate update, 2026-12-03.** An integrated experimental PPE-1 is now the Tiny Tapeout top. The [operating instructions](info.md) describe the current downloadable hardware. The earlier planning and receiver experiments below are retained as dated records. Release criteria and owner sign-off remain open.

Status — open for owner review. The ISA will specify what a program can observe and change. Instruction memory will hold the assembler's encoded words. The [experimental receiver](../experiments/receiver/demo.py) has a provisional encoding and two executable examples. The production encoding and pin update semantics await review.

| Semantic family to evaluate | Questions the specification must answer |
| --- | --- |
| Data movement and shift | What operands and immediates fit? Which shift direction and shift-in bit are available? Define carry, flags, and width truncation. |
| Masked GPIO write and direction | Which pins are writable and on which edge? Can data and direction commit atomically? Give the open-drain encoding and observable idle state. |
| Sample and wait on pins | Does a read return synchronized levels or a latched event? Specify observation cycle, timeout result and behavior when the condition is already true. |
| Delay and timer | Define units, first and last counted edge, zero, maximum count, expiry and cancellation. Compare an instruction-relative wait with an absolute deadline to avoid drift across variable paths. |
| Branch and loop | Define branch condition, target units, alignment, fall-through, taken/untaken latency and out-of-image behavior. |
| Host exchange and halt | Define payload availability, backpressure, status, safe completion and behavior if the host stops responding. |

## From a trace to an encoding

1. Write a cycle table for a UART receive bit and an I²C ACK slot. Identify the minimum state and pin transitions at each edge, including an asynchronous input arriving just after the sampling edge.
2. Describe each candidate instruction using operands, pre-state, post-state, PC effect, memory accesses, pin effects, latency and exceptional behavior. Compare fetch latencies using the candidate memory's actual port model.
3. Compare a compact fixed-width encoding with an extended-immediate form. Count instructions, encoded bytes, fetch cycles and unreachable/illegal encodings for representative programs. Evaluate address, operand, instruction and timer widths independently.
4. Once approved, specify the binary layout, bit numbering, loader byte order, reset entry, labels and relocation, assembler diagnostics and illegal-instruction response. Include hand-checked encoding examples and golden execution traces for an independent decoder/retirement check.

Example acceptance question for a masked write: after a commit with mask M, does every unmasked output retain its previous value, including when a stop request coincides with commit? The answer needs an explicit priority rule. Apply the same reasoning to output enables.
