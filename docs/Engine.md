# PPE instruction reference

All four engines share the base instruction set. PPE0 and PPE1 also support the optional B601 profile described below. PicoRV32 runs the controller firmware. A PPE executes 16-bit words in a private 256-word memory. The controller and PPE have distinct address spaces. Programs share the common reference clock and may use different local lane numbers for the same physical route in different leases. See [Programming](Programming.md) for routing and controller access.

## From assembly to execution

Run these commands from the repository root.

    python3 sdk/assembler.py --isa v6 sdk/pulse.ppe
    python3 sdk/assembler.py --isa v6 --format bin -o pulse.bin sdk/pulse.ppe
    python3 -I -B sdk/firmware.py

The sample assembles to 2111, 13ff and 0000 in hexadecimal. The binary file stores each 16-bit word little-endian. For the PPE seal, feed its high byte first to CRC-16/CCITT-FALSE, initial value 0xffff and polynomial 0x1021, without reflection or final XOR. The firmware builder shows this ordering and the separate CRC for the CPU image. Changing the pulse changes the firmware. The builder compares against pinned test images and will report a mismatch on intentional changes.

Each successful START primes a synchronous read. The first instruction executes on the next rising edge if no host override intervenes. A non-stalling instruction consumes one rising edge. Taken branches have no extra bubble. WAIT, DELAY and queue operations can hold the PC. Counts below refer to execution edges and exclude upload, host software, router guards, sampling latency and pad delay.

## Word format

All constants in the encoding column are hexadecimal. Combine fields by bitwise OR. L is a two-bit local lane, V is a single logic level, D is 0 for LSB first and 1 for MSB first. T is an absolute eight-bit word address. Other unused fields must be zero.

| Assembly | Encoding | Effect |
|---|---|---|
| END | 0000 | Copy RX to result, set done, release all lanes and stop. |
| DELAY N | 1000 + (N−1) | Consume N clocks, 1 through 4096. |
| DRIVE M,B,E | 2000 + (M << 8) + (B << 4) + E | Update selected lanes with four-bit mask, data and enable fields. |
| WAIT L,V,N | 3000 + (L << 10) + (V << 9) + (N−1) | Check up to 512 samples. Match wins on the last allowed sample. Otherwise fault. |
| SAMPLE L,order | 4000 + (D << 2) + L | LSB shifts RX right and inserts at bit 7. MSB shifts left and inserts at bit 0. |
| TXBIT L,order | 5000 + (D << 2) + L | Present the selected end bit of TX on L, shift it out and insert zero. |
| COUNT N | 6000 + N | Set the single counter to 1 through 255. |
| LOOP T | 7000 + T | Decrement and branch if the old count exceeded one. Zero faults. |
| EXPECT L,V | 8000 + (V << 2) + L | Fault on a different sampled level. |
| JUMP T | 9000 + T | Transfer to T. |
| TXIMM B | a000 + B | Load one byte into TX. |
| TXRELOAD | a100 | Copy the staged host byte into TX. |
| TXFROMRX | a101 | Copy RX directly to TX. RX is unchanged. |
| CALL T | b000 + T | Save PC+1 and branch. A nested call or an invalid return address faults. |
| RET | c000 | Consume the single saved return address. Missing link faults. |
| BRPIN L,V,T | d000 + (L << 10) + (V << 9) + T | Branch on match. Bit 8 is reserved outside B601. Target validity is checked even on a miss. |
| FAIL | e000 | Fault and release outputs. |
| CHECKPOINT | e001 | Complete like END on a pending or simultaneous stop request. Otherwise continue. |
| TXGET N | f000 + (N−1) | Pop the oldest queued TX byte into TX or wait. |
| RXPUT N | f800 + (N−1) | Enqueue RX when space is available or wait. |

Queue budgets range from 1 to 2047 observations. FOREVER encodes 07ff in the low eleven bits and has no finite completion bound. The two-entry TX and RX queues use their occupancies before the edge. For instance, a push to an empty TX queue does not satisfy TXGET on that same edge. A full or empty queue can cause a finite-budget fault even if the peer makes progress on its last edge. Use bounded waits when a later CHECKPOINT must be reachable.

## B601 profile on PPE0 and PPE1

The profile is off after reset or CLEAR. Upload exactly 256 words, SEAL and choose a WINDOW with both endpoints below 128. While idle, issue engine command E with argument B601. An invalid selection faults, including on PPE2 and PPE3. See [Programming](Programming.md#optional-b601-profile) for the MMIO sequence. The supplied base assembler does not emit these extension words. [The public-pin regression](../test/b601.c) shows their literal encodings.

| Word (hex) | Effect |
|---|---|
| D100 + (L << 10) + (V << 9) + T | Arm or replace one level guard. Validate the target in the active window now. From the next execution edge, a match on sampled lane L redirects to T, suppresses the interrupted instruction or table return, clears the guard and resets elapsed time. |
| A10A | Disarm the guard if the previous guard does not trigger on this edge. |
| A580, A5C0 | Read word 128 + RX[5:0] or 192 + RX[5:0] respectively. Load TX from bits 7:0 and the equality flag from bit 8. Higher bits are ignored. RX is unchanged. |

Arming or disarming takes one execution edge. A guard hit consumes one redirect edge. It can preempt a stalling wait or queue operation, and leaves current pin drive intact. Program the handler to release pins when needed. A table operation uses the same single-port SRAM for one request edge and one return edge. The next instruction can execute on the third edge. Keep that instruction inside the active window or the return faults. Pages 0 and 1 fault on table requests. Execution windows cannot enter the upper half while B601 is active.

PARK, a valid WINDOW, END, a completed CHECKPOINT, fault and a new start clear transient guard and table state. The profile survives PARK, new valid windows and ordinary execution faults. CLEAR, reset or a failed SEAL invalidate the image and the profile. A parked image therefore retains its interpretation. The base fetch behavior discussed below applies outside B601.

## Pins and safe program changes

The sample path uses two rising-edge registers. Allow the synchronizer to fill. Enabling the filter requires four consecutive equal synchronized samples to change a qualified value, starting with cleared history after reset, CLEAR, PARK or valid WINDOW. Timing at a physical pad also depends on the selected mapping and the falling-edge output stage. A DRIVE that releases a driven lane holds its previous data through the release edge. In open-drain mode a requested high releases the lane. External pull-ups remain necessary. The pulse example requires push-pull for an actively driven high.

For replacement, stop at a protocol-safe boundary, check completion, then CLEAR, configure, APPEND each word, SEAL and verify status before START with the exact image length. A bad seal invalidates the image. START itself checks length but does not require a seal. PARK and valid WINDOW preserve the image and discard running context, pending stop and both queues. A valid window has inclusive endpoints within the loaded image. Select it before configuring lane behavior, since WINDOW restores the open-drain default. Reset and CLEAR invalidate length without erasing the RAM.

Terminate intentionally. Outside B601 an instruction that falls off the window can prefetch the following word, including a wrapped read of address zero after word 255. The full nine-bit PC is checked before execution. On an invalid slot the engine faults and drops enables unless reset or a higher-priority command intervenes. This is execution containment, not read isolation. Do not use program windows as a confidentiality boundary.
