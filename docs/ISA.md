# PPE-1 instruction set and host interface

This document specifies the V6 competition candidate. The owner selected V6 as the lead and V5 as a fallback. Words are 16 bits, addresses are instruction-word indices 0–255, and program-window endpoints are inclusive. A 9-bit internal PC/length distinguishes address 255 from one-past-the-end. The complete reference and negative tests accompany the [RTL](../src/ppe_engine.v).

## Instruction effects

An instruction normally takes one rising edge. Timed operations below count their own issue edge. A successful input test on the final observation wins. An illegal word, invalid control target or out-of-window fetch faults and releases all output enables. The shift order is a program operand. In LSB mode RX shifts right and inserts the sampled bit at bit 7; TX emits old bit 0 and shifts right. In MSB mode RX shifts left and inserts at bit 0; TX emits old bit 7 and shifts left. Shifted-in TX bits are zero.

| Mnemonic | Word format (hex or bit positions) | Effect |
|---|---|---|
| END | 0000 | Publish RX and set DONE. All four lanes release. |
| DELAY n | 1000 + n − 1 | Hold for 1–4,096 edges, then advance. |
| DRIVE mask,value,en | 2mve | Bits in the mask select lanes to update together. For an open-drain lane, writing a high value or zero enable releases it. Other lanes retain their values and enables. |
| WAIT lane,level,n | 3xxx, lane [11:10], level [9], n−1 [8:0] | Check the observed level once per clock. Fault unless it matches within 1–512 observations. |
| SAMPLE / TXBIT lane,order | 4xxx / 5xxx, order [2], lane [1:0] | Shift a pin sample into RX or an outgoing bit onto one lane. Order 0 denotes LSB first. TXBIT respects open-drain mode. |
| COUNT n / LOOP target | 60nn / 70tt | Load the shared 8-bit count (1–255). LOOP decrements and branches if the old count exceeded one. Executing LOOP with zero faults. |
| EXPECT lane,level | 8000 + level[2] + lane[1:0] | Mismatch faults. |
| JUMP target | 90tt | Set PC to the target. |
| TXIMM byte / TXRELOAD | A0nn / A100 | Replace TX with a literal or the staged host byte. |
| TXFROMRX | A101 | On the issue edge, copy the pre-edge 8-bit RX value to TX. This consumes one clock and leaves RX, the FIFOs and GPIO unchanged. V5 treats this word as illegal. |
| CALL target / RET | B0tt / C000 | One saved return PC. Nested calls, a return without CALL, or a return address outside the window fault. |
| BRPIN lane,level,target | Dxxx, lane [11:10], level [9], zero [8], target [7:0] | Branch on a pin. The target is validated even if the branch will fall through. |
| FAIL / CHECKPOINT | E000 / E001 | FAIL faults. CHECKPOINT releases all lanes, publishes RX and sets DONE only when STOP was requested, including on the same edge. Otherwise it advances. |
| TXGET / RXPUT n | Fxxx, RXPUT [11], deadline [10:0] | Queue to TX, or RX to queue. Codes 0–2046 encode 1–2,047 attempts. Code 2047 waits without limit. A successful operation consumes one edge. |

Unassigned instruction forms and nonzero reserved operand bits fault. A valid intentional infinite loop can run forever. A 2-flop input synchronizer means a pin change meeting setup at edge N can first be used by an instruction at edge N+2. Enabled filters require four equal synchronized samples, adding three clean-edge clocks. Poll frequency adds program-dependent latency. These counts do not bound analog metastability or pin rise time.

For push-pull lanes in V4d, a masked release that would change value and disable a previously driven lane holds its old data value on that release edge. A terminal instruction or host fault, CLEAR or PARK releases its pins and preserves any previously driven high level for the first isolated edge. An idle cycle clears the disconnected raw data. An explicit DRIVE on an already disconnected lane can preload its next value. Assert OE after preload when first driving an external push-pull bus. An asynchronous change to reset or enable gates OE immediately and has a different path. Firmware should still finish with the peer's required idle state.

## Host pins and commands

Idle CS_n high and SCLK low. Set ui[2] before raising ui[1] while ui[0] is low. Hold each half period, data setup and CS transition for at least four running system clocks. Each frame is 24 bits MSB first, comprising zero bits [23:20], command [19:16] and argument [15:0]. Raising CS commits it. Keep the readback page stable when sampling. A held reset/disabled design must see an idle-high CS before a new frame. Too few or too many bit edges or a nonzero header fault the transport.

| Code | Name | Host-visible effect |
|---|---|---|
| 0 / 7 | NOP / READ | No state change or timing stall. Readback pages are continuously available. |
| 1 | CLEAR | Release the pins, discard all image validity and queued data, reset CRC and execution state. Allowed during execution and after a fault. |
| 2 | APPEND | Write the argument at the current end of an idle, unsealed image. Exactly 256 words can be appended. |
| 3 | CONFIG | Low nibble selects open-drain. Bits [7:4] enable the per-lane input filters. Apply in idle state after window selection. |
| 4 | DATA | Stage the low byte for START or TXRELOAD. |
| 5 | START | The full argument must equal the nonzero loaded image length. Start at the window base with clean execution context and preserved queues. |
| 6 | ABORT | Stop immediately, set sticky FAULT and release lanes. It can truncate a transfer. |
| 8 | TXPUSH | Enqueue the low byte. The upper byte must be zero and room must exist. |
| 9 | RXPOP | Remove the oldest byte if present. Argument must be zero. Valid RXPOP also drains good bytes after a later fault. Other commands are ignored while faulted except CLEAR/PARK. |
| A | WINDOW | Argument [7:0] is first and [15:8] is last. Requires idle/completed, first ≤ last and last < image length. Keep the image/seal, flush queues, release pins, clear context and reset configuration to all open-drain, filter off. |
| B | PARK | Argument zero, any state. Force release, clear fault, queues, result, modes and context; keep image validity, seal and selected window. |
| C | REQUEST | Argument zero. Set a cooperative stop request while running. Idle and completed requests are harmless. A program without a reachable CHECKPOINT may need PARK. |
| D | SEAL | Compare the argument to the upload CRC. A matching nonempty image becomes read-only. A mismatch clears image validity and faults. The previous contents cannot run after PARK. |

Concurrent accepted host queue operations and instruction retirements use pre-edge occupancy. A queue that was full or empty cannot use a same-edge opposite operation as bypass. TXPUSH when full and RXPOP when empty fault a healthy engine. Each FIFO has depth two. Switching windows deliberately discards queued bytes, so drain results first. Early START from reset without a valid image faults. CLEAR recovers by discarding the image; PARK can recover a still-valid image.

Read page 0 for the most recent completed RX result; page 1 for A0 idle, A1 running, A2 done or A4 fault. On page 2, bit 7 means sealed, bit 6 pending stop, [5:4] TX count, [3:2] RX count, bit 1 TX room on a healthy device, and bit 0 RX data available. Page 3 returns the oldest RX byte, or zero when empty. Peeking does not consume a byte.

CRC-16/CCITT-FALSE uses seed FFFF, polynomial 1021, no reflection or final XOR. Process the high byte of each instruction first. Sealing is optional in hardware and enabled by the checked driver. It protects the uploaded data from accidental errors, excluding runtime control and payloads. The image and host are trusted.

The host and assembler live in [tools](../tools/README.md). The ordinary six-bit assembler targets the compatible 64-word subset. Use [the resident linker](../tools/resident.py) for up to 256 words, relocation and CHECKPOINT. Earlier encoding notes are in the [planning archive](history/early-ISA.md).


## Choosing an instruction version

Use `python3 -m tools.resident programs/uart_echo.ppe programs/sensor_uart.ppe --hex image.hex --map windows.json` for the V6 resident image. Add `--isa v5` when targeting the fallback. The older legal words retain their encoding. The one-byte UART echo and I²C register-to-UART bridge need no host transfers between START and DONE. The persistent [UART service](../programs/uart_service.ppe) handles separate request/response transactions in a loop until a CHECKPOINT observes REQUEST.

## Selection and restart

Hold reset low for several running system clocks after power-up or selection. The V6 wrapper clears two release stages when either selection or reset goes low. A qualified enable requires two rising clock edges after both inputs return high. The raw input and qualified stage jointly isolate the engine and its pin enables. The engine sees reset on those recovery edges. Supply idle-high CS, reload the image and reapply configuration before START. A normal host PARK retains the loaded image. Actual shuttle power loss never permits RAM retention to be assumed. Digital simulations of subclock pulses do not specify the analog minimum pulse at a package pin.
