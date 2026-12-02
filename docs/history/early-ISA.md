# Instruction-set design worksheet

**Candidate update, 2026-12-03.** An integrated experimental PPE-1 is now the Tiny Tapeout top. The [operating instructions](../info.md) describe the current downloadable hardware. The earlier planning and receiver experiments below are retained as dated records. Release criteria and owner sign-off remain open.

Status — open for owner review. The ISA will specify what a program can observe and change. Instruction memory will hold the assembler's encoded words. The [experimental receiver](../../experiments/receiver/demo.py) has a provisional encoding and two executable examples. The production encoding and pin update semantics await review.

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

## Candidate 3 instruction contract

A word is 16 bits. Except for explicit waits and queue stalls, an instruction issues on one rising system edge. A GPIO change takes effect just after that edge. Each instruction reads the previous second synchronizer stage. An input change that meets setup at edge N can first influence an instruction at N+2. Phase, metastability and board delay can extend observed response time. A poll loop adds its own cycles.

| Mnemonic | Encoding in hexadecimal or by bit field | Effect |
|---|---|---|
| END | 0000 | Publish the RX byte, release all lanes and set DONE. |
| DELAY n | 1000 + n − 1 | Remain on the word for 1–4,096 rising edges in total. |
| DRIVE mask,value,en | 2mve | Change data and direction of selected lanes atomically. In open-drain mode a high value releases the pin. |
| WAIT lane,level,n | 3xxx, lane [11:10], level [9], n−1 [8:0] | Check once per clock for 1–512 observations. A match on the last observation succeeds. |
| SAMPLE / TXBIT lane,order | 4xxx / 5xxx, order [2], lane [1:0] | LSB order shifts right, inserting sampled data at bit 7 or emitting old bit 0. MSB order shifts left. TXBIT drives the lane in its configured electrical mode. |
| COUNT n / LOOP target | 60nn / 70tt | Load one shared repeat count (1–255). LOOP decrements and branches when the old count exceeds one. Zero faults. |
| EXPECT lane,level | 8000 plus level [2], lane [1:0] | Mismatch faults. |
| JUMP target | 90tt | Jump to an address inside the image. |
| TXIMM byte / TXRELOAD | A0nn / A100 | Replace the shift register with a literal or the staged host byte. |
| CALL target / RET | B0tt / C000 | One return slot. Nested calls, missing returns or an out-of-range return address fault. |
| BRPIN lane,level,target | Dxxx, lane [11:10], level [9], target [5:0] | Branch on the observed input. The address is checked even when the branch falls through. |
| FAIL | E000 | Release the pins and set sticky FAULT. Reserved E words also trap. |
| TXGET / RXPUT n | Fxxx, receive [11], deadline [10:0] | Queue to TX or RX to queue. Codes 0–2046 permit 1–2,047 observations. Code 2047 waits indefinitely. ABORT and reset remain available. |

Targets occupy six bits in candidate 3. Encodings with nonzero reserved instruction bits fault. DRIVE and DELAY use all their operand bits. On an unsuccessful run the previous published result stays available until CLEAR or reset. START checks the full uploaded length, resets the local execution context, preserves queued bytes and starts at word zero. Once faulted, CLEAR or reset is required. State is volatile. A malformed or out-of-range image cannot be relied upon to finish within a finite time when valid loops or unbounded queue waits are present.
