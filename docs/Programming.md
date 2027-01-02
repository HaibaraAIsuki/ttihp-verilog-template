# Programming PPE-1 C+

This guide targets `tt_um_haibara_ppe1_cplus` with one PicoRV32 controller, four programmable protocol engines and the full pin router. The external host boots the controller. Firmware then loads engine programs and chooses which logic controls the pins. A separate synchronous peer supplies and consumes streaming data. All addresses below are byte addresses. Bit 0 is the least significant bit.

## Run the packaged example

Start in the directory containing `info.yaml`. The direct simulation uses Python 3.10 or newer, Icarus Verilog and `vvp`. It runs the supplied firmware without a compiler or PDK.

```sh
sha256sum -c MANIFEST.sha256
python3 -I -B sdk/assembler.py sdk/pulse.ppe --isa v6
python3 -I -B test/smoke.py
```

The smallest engine program in this example is [pulse.ppe](../sdk/pulse.ppe).

```text
DRIVE 1,1,1
DELAY 1024
END
```

The assembler prints `2111`, `13ff`, `0000`. The program CRC is `0x9fab` over the six bytes `21 11 13 ff 00 00`. The SDK builds a descriptor named `pulse`. The following standalone variant reduces the full example to one pulse with an explicit error cleanup path. It uses the initial narrow pin mapping and push-pull output. Reserve UIO0 for this demonstration and keep other drivers off that line.

```cpp
#include "ppe.hpp"
// firmware.py supplies the generated pulse descriptor by forced inclusion.
extern "C" unsigned demo(unsigned) {
    ppe::Engine e(0);
    ppe::u8 answer = 0;
    auto rc = e.load(pulse);
    if (rc == ppe::Error::ok) rc = e.start(pulse, 0);
    if (rc == ppe::Error::ok) rc = e.wait(answer, 1024);
    e.park();
    return rc == ppe::Error::ok ? 0 : 1;
}
```

The runnable [demo.cpp](../sdk/demo.cpp) also tests configuration rejection and transitions through pulse, generic stream, digital RMII, generic stream and pulse. The direct test expects 30,910 MAC edges at 10 Mbit/s and 3,091 at 100 Mbit/s, matching both frozen trace hashes. It checks the final status `0xc1` with UIO released. Its peer deliberately causes errors that firmware expects to see. Running that exact image with an idle peer can leave firmware polling forever. Use a timeout in a standalone host.

To rebuild the supplied images with the GNU RISC-V bare-metal toolchain, including GCC/G++ 13.2.0 and objcopy, run the following command.

```sh
python3 -I -B sdk/firmware.py
```

The default build reproduces the archived `test/10.hex` and `test/100.hex`
in `sdk/build/`. Both this check and the V9 fixture generator use the
[original helper](../experiments/v8/sdk/ppe.hpp) so their instruction
schedules stay reproducible. Each line is one UI byte for one rising edge.

Use `python3 -IB sdk/firmware.py --checked` for a new build with the
[current SDK](../sdk/ppe.hpp). The images go to `sdk/build/checked/`.
The extra MMIO checks change controller timing. Run
`python3 -IB verification/retirement/sdk/check.py` to compare both MAC
pin traces and exercise error handling on the complete RTL. For the
pulse-only variant, replace `sdk/demo.cpp` in a copy, use `--checked`
and boot `sdk/build/checked/10.hex`. With UI and UIO inputs at zero after start, expect UIO0 driven high for 1,025 clocks (20.50 µs at 50 MHz), followed by release and eventually UO `0xc1`. The comparison script and the packaged regression intentionally expect the original multi-stage demo.

## Controller and SRAM

Compile freestanding little-endian RV32I with `-march=rv32i -mabi=ilp32`. The controller has 32 integer registers and starts at PC zero. Hardware multiply, divide, compressed instructions, IRQ, PCPI and cycle/instruction counters are disabled. Illegal-instruction and misalignment traps are enabled. Align words to four bytes and halfwords to two. In the configured V10 core, a misaligned halfword or word load or store traps before any data request reaches SRAM or MMIO. The prefetch of a different instruction can still occur. Byte accesses at odd addresses remain legal. A taken branch or jump to a target with bit 1 set traps. JALR first clears bit 0. A misaligned JAL or JALR leaves its link destination unchanged. For aligned jumps with a nonzero destination the link is PC + 4. An untaken conditional branch ignores the alignment of its unused target. This change does not add recovery or define unsupported MMIO reads. An instruction target that fails alignment cannot issue a read to the rounded address. There is no firmware trap handler here. Reset and reload on a CPU trap. Instruction timing varies with the instruction and memory handshake. Schedule bit timing on the engines or stream logic.

The controller accepts the base FENCE opcode with funct3 zero. Software should write zero in rd and rs1, as specified by the [RV32I memory ordering rules](https://docs.riscv.org/reference/isa/v20260120/unpriv/rv32.html). The core ignores those fields and issues no register write or load/store for any ordering mask or fm value. This single-issue design completes data accesses in order. FENCE.I, CSR access, privileged instructions and optional extensions outside the implemented subset trap. ECALL and EBREAK also end in the trap state.

| Address or storage | Capacity | Use |
|---|---:|---|
| `0x0000–0x0fff` | 1,024 × 32 | Writable boot image, code, constants, initialized data and stack |
| `0x1000–0x17ff` | 512 × 32 | Scratch RAM, explicitly initialize before reading |
| `0x4000–0x40ff` | MMIO | Controller, four engines and pin router |
| One private SRAM per engine | 256 × 16 each | Load via commands. No direct CPU address |

The six SRAMs hold 8 KiB total. [rv.ld](../sdk/rv.ld) limits linked contents to 3,584 bytes, reserves the upper 512 bytes of boot RAM and rejects nonempty BSS. [crt.S](../sdk/crt.S) initializes the stack pointer to `0x1000` for hart zero, calls `demo(0)`, writes success or failure, then loops. Do not rely on zeroed registers or retained RAM. The linker does not automatically use scratch RAM. Instruction fetch and data access share the CPU port. A request accepted on a rising edge produces registered acknowledgment and read data for the CPU. A poll budget counts software iterations, not clock periods.

## Boot over UI

Use a shared clock. The packaged tests assume 50 MHz, a 20 ns period. Present each UI byte with setup and hold around a rising edge. There is no per-byte acknowledgment. No UIO driver is enabled before execution.

1. Assert reset or deselect. Outputs are masked immediately. With `ena=1` and `rst_n=1`, drive UI zero for four rising edges as in the tests. The release pipe occupies the first two clocks. Expect UO `0x01`.
2. Prepare exactly 4,096 bytes. The supplied builder pads with `0xa5`. For each consecutive four-byte group in memory order, reverse the bytes, then send the high nibble before the low nibble of each byte. Send nibble `n` as `0x80 | n`. The first word `0x000042b7` occupies memory bytes `b7 42 00 00` and travels as `80 80 80 80 84 82 8b 87` in hexadecimal.
3. After 8,192 data edges UO is `0x41`. Compute CRC-16/CCITT-FALSE over the 4,096 reordered bytes, excluding command prefixes. Use initial value `0xffff`, polynomial `0x1021`, MSB first, no reflection or final XOR. Send four CRC nibbles from most significant to least as `0x90 | n`. The decoder checks zero residue. The supplied 10 and 100 images use CRCs `0xacea` and `0x2bbb` respectively.
4. Require `0x51`, then send `0x40` for one edge and return UI to zero. With no pauses the payload, CRC and start take 8,197 clocks, or 163.94 µs at 50 MHz, excluding reset and software startup. Zero bytes are idle before start. An unexpected nonzero command latches rejection. CRC failure after a full load yields `0x61`.
5. Before start, recover with one `0x20` edge followed by four zero edges. Check `0x01` and resend the complete image. During execution `0x20` is ordinary pin input. To reload after start, reset or deselect first. CRC detects accidental corruption and provides no authentication.

The following Python function accepts memory-order binary bytes and returns the sequence before the start command.

```python
from binascii import crc_hqx

def boot_bytes(image):
    if len(image) != 4096:
        raise ValueError("expected a complete 4096-byte CPU image")
    ordered = b"".join(image[i:i+4][::-1] for i in range(0, 4096, 4))
    crc = crc_hqx(ordered, 0xffff)
    return (bytes(0x80 | int(x, 16) for x in ordered.hex()) +
            bytes(0x90 | int(x, 16) for x in f"{crc:04x}"))
```

### UO changes meaning with ownership

Before start, bits 6, 5, 4 and 0 mean full, rejected, verified and visible loader. Bits 7 and 3:1 are zero. Reset, deselection or restart masking gives zero. During execution without a lease the bits are as follows.

| Bit | Meaning |
|---|---|
| 7, 6 | Started, full image |
| 5 | Sticky bad access or firmware failure |
| 4 | CPU trap |
| 3, 2 | Any engine fault, any engine running |
| 1, 0 | Unused second hart, hart zero finished |

`0xc1` reports successful completion of the supplied firmware. A finish write alone does not stop the controller. While a lease is active UO carries routed outputs. Never infer firmware completion from arbitrary routed bytes.

## Controller register map

Use aligned 32-bit volatile loads and stores. The C++ helper `ppe::io(offset)` adds `0x4000` to a **byte offset**. For example, `io(24)` addresses `0x4018`. Reserved offsets are outside the programming contract. Access outside all three mapped ranges sets the sticky bad flag.

| Address | Access | Meaning |
|---|---|---|
| `0x4000` | R | Hart ID, always zero here |
| `0x4004` | W | Full-word write latches finished |
| `0x4008` | W | Any store latches failure. The written error number is not retained |
| `0x4010` | R/W | Bit 0 records a rejected controller access. Any full-word write clears it |
| `0x4014` | R/W | Bit 0 selects legacy narrow (0) or wide (1) pin mapping. Write only while unleased, outside guard and with no engine running |
| `0x4018` | R/W | Stream selector on write, selector and live internal status on read |
| `0x401c` | R/W | Pin lease, guard and router rejection |
| `0x4028` | R/W | Group readiness and ARM mask |
| `0x402c` | R/W | Read mailbox 1 or write FIRE |
| `0x4030–0x403c` | R | [V9.1 mailboxes](V9.md), word stride, valid in bit 16 |
| `0x4020`, `0x4024` | R/W | Reflected CRC-32 polynomial and expected residue for framed MAC |
| `0x4040 + 4e` | R | Engine status, `e=0..3` |
| `0x4080 + 4e` | W | Engine command in bits 19:16, argument in bits 15:0. Write zeros in bits 31:20. Hardware ignores those bits |
| `0x40c0 + 4i` | W | Route slot `i=0..15`, written once per map |

Engine status gives RX head in 31:24, sealed in 23, stop requested in 22, TX count in 21:20, RX count in 19:18, TX ready in 17, RX valid in 16, result in 15:8, fault in 2, done in 1 and running in 0. Reading does not pop the RX queue. Check RX valid before interpreting the head. Both queues hold two bytes. See [Engine.md](Engine.md) for instruction and command details.

Write zero to unused engine argument bits. At the engine input, CLEAR
ignores all 16 argument bits and can interrupt execution. NOP and READ
ignore the argument and allow normal execution to continue. An accepted
CONFIG or DATA consumes only bits 7:0. TXPUSH requires a zero high byte
and room in the queue. RXPOP requires a zero argument and available data.
PARK and REQUEST require zero arguments. An invalid argument for one of
these four commands faults a fault-free engine. These rules apply to
commands delivered to the engine. At the group controller, even a NOP
addressed to an armed member cancels that arm. The 16-bit words stored in
instruction SRAM have a separate [encoding contract](Engine.md).

In the V10 C++ helper, `load` and `start` require a non-null image
and a length of 1–256 words before packing a command. An out-of-range
size cannot truncate to a different valid length. `load`, `start` and
`wait` return `Error::denied` for an unowned engine, an existing
controller rejection, a stream lease or the router guard interval.
Inspect the rejection cause and explicitly acknowledge it before
retrying. The helper leaves the sticky diagnostic intact. A length
mismatch detected by START returns `Error::fault`. The engine exposes
no digest of the resident image for START to check. Use the same
descriptor as the successful load, and reload when in doubt.

`Engine::load` clears the engine, configures its pins, appends the words and checks SEAL. `start` checks the sealed status and submits data and length. The hardware START command checks the nonzero length against the loaded length. Raw commands can bypass the SDK seal policy. Check the controller rejection flag and engine status after issuing commands. A wait timeout leaves the engine state unchanged. Request a cooperative stop at a program checkpoint or use engine PARK to abort and release outputs. PARK retains the image and resets the engine configuration, including open-drain defaults. Reconfigure before reusing a push-pull image.

## Optional B601 profile

PPE0 through PPE3 can independently select the sampled-level guard and a 128-word table. All four start in the base profile and use the same public pin interface. Ordinary programs can use all 256 words. A B601 program reserves the entire upper half for data. The [2+2 release](https://github.com/HaibaraAIsuki/ttihp-verilog-template/blob/31c4024ff537c6acdb2c0fb8d26d564d4a80f3fa/docs/Programming.md) rejects the B601 command on PPE2 and PPE3. Identify the hardware revision before issuing commands.

1. CLEAR, APPEND the 256 words and SEAL the full image including table words. Require the sealed bit with fault and running clear.
2. Set WINDOW to an inclusive code interval in words 0 through 127. For example, write `0x000a0700` to select words 0 through 7.
3. For idle PPE i, where i is 0 through 3, write `0x000eb601` to `0x4080 + 4*i`. Check fault bit 2 at `0x4040 + 4*i`. A rejected selection faults the engine. PARK clears a fault and retains the loaded image and active profile. CLEAR before changing profiles.
4. Configure drive and filtering after WINDOW. START with `0x00050100` for the full 256-word image, or use an eligible group launch. Observe the [guard and table timing](Engine.md#b601-profile-on-all-four-engines) when budgeting a program.

The `b601_quad` cocotb test exercises a malformed selection and valid operation on every engine. The [linked RV32I image](../test/b601.code) precedes boot padding and framing. With RISC-V GCC 13.2.0 and cocotb installed, `make -C test check-v10-images` also checks the 97-word and 99-word SPI fixtures. The [build script](../programs/v10/build.py) produces fully framed loader inputs and private images. The 99-word program assumes all 128 table entries are valid. Use the 97-word version when the branch on a table miss is required.

A writer fault at edge E masks that slot's data, valid and fresh signals by E+1. A read sampled on E still sees the previous commit. Normal END preserves a publication. A CPU read issued before the fault can complete after it. See [the mailbox contract](Engine.md#register-and-mailbox-extensions).

## Pin mapping and handoff

Without a lease, narrow mode routes engine `e` output bit 0 to UIO`e` and its local input `j` to UIO`(e+j) mod 8`. Wide mode routes engine 0 to even UIO indices and engine 1 to odd indices, in increasing order. Engines 2 and 3 can read those same even and odd banks respectively but have no wide-mode output. UI and UO remain outside these legacy engine mappings.

The full router has 16 input selectors and 16 output selectors sharing 16 words. Input physical IDs 0–7 mean UI0–7 and 8–15 mean UIO0–7. Output physical IDs 0–7 mean UO0–7 and 8–15 mean UIO0–7. In engine mode logical ID `4*e+j` is local bit `j` of engine `e`. In streaming mode logical 0–7 form the host byte and 8–15 form the peer byte.

| Slot i field | Meaning |
|---|---|
| 3:0 | Physical source for logical **input i** |
| 7:4 | Logical source for physical **output i** |
| 8 | Allow the selected source to drive this output subject to its own enable |
| 9 | Open drain, legal only on slots 8–15. A logical high releases the pad |
| 31:10 | Write zero |

These selectors run in opposite directions. For engine 0 bit 0 on UIO0, start with all words equal to their slot number, set word 0 to `0x008` and word 8 to `0x108` for push-pull or `0x308` for open drain. The unused logical input 8 also sees UIO0. For bidirectional open drain configure the engine drain mask as well and use a suitable external pull-up. A disabled dedicated UO reads as zero externally. Only UIO has a controllable output enable. Check external ownership before enabling any driver.

1. Finish the transaction. Stop and PARK engines so running and all local output enables are zero. Drain streams before releasing them. Router PARK does not wait for the last frame.
2. Write zero to `0x401c`. Poll its low nibble for zero with a deadline. Read bits 3:0 as router rejected, guard, stream, enabled. A blocked request can leave the previous lease intact. A successful PARK clears the table and router rejection and restores legacy mapping after a one-clock guard.
3. With no lease or guard and all engines parked, configure CRC and rate if needed. Check `0x4010` separately. Write every route word exactly once, including unused slots. Duplicate writes, invalid fields or an incomplete acquisition can latch router rejection.
4. Write 1 to `0x401c` for engine mode or 2 for streaming. After the guard require a low nibble of 1 or 3 respectively. On rejection, make the clients idle, issue PARK and reconstruct the full map. `ppe::acknowledge()` clears only `0x4010`.
5. Start clients only after the lease is confirmed. Engine commands are blocked during streaming and guard. Rate and CRC changes are blocked while leased, guarding or any engine is active or driving.

Use `ppe::pins::Map(false)` for this full router. [pins.hpp](../sdk/pins.hpp) can apply engine maps and generic stream rates 0–3. Its `apply` rejects higher selectors. For MAC mode follow the explicit register sequence in [demo.cpp](../sdk/demo.cpp).

Engine logic samples on rising edges with input synchronization. Leased output data and enable are staged together on falling edges. The next rising edge is only 10 ns later at 50 MHz, before subtracting output, board and receiver delays. Generic and MAC streams expect synchronous inputs. The example uses a digital peer and makes no electrical timing guarantee.

## Streaming and digital RMII

Write `0x4018` with bits 31:3 zero. Bit 2 selects MAC and bits 1:0 select mode. On **read**, MAC selection moves to bit 10, bits 9:2 carry the live internal output byte during transfer and bits 1:0 retain the mode. Bits 9 and 8 are sticky TX starvation/underflow and RX overrun/error during the current transfer. Sample flags before release. Configure the polynomial and residue before choosing framed mode. The hardware checks polynomial bit 31 on selection and again on acquisition. Firmware must supply the correct values.

| Write | Clocking at 50 MHz |
|---|---|
| 0, 1, 2, 3 | Generic stream. One bit at alternating 13/12-clock intervals, one bit every two clocks, one bit each clock, or two bits each clock |
| 4, 5 | Raw MAC at 10 or 100 Mbit/s. Host supplies the framing bytes |
| 6, 7 | Framed MAC at 10 or 100 Mbit/s. Use `0xedb88320` and `0xdebb20e3` at `0x4020` and `0x4024` |

The table below uses logical indices before remapping. Use an identity input map and enable outputs 0–11 for the straight-through example. The 100 Mbit/s demo XORs each index with 4 in both directions, swapping nibbles within each bank during the MAC lease only.

| Logical signals | Generic stream | MAC |
|---|---|---|
| Host inputs 3:0, 4, 5 | TX nibble, TX valid, RX consume | Same. Set input 6 high to qualify **all** host input bits and input 7 high on the final TX nibble |
| Host outputs 3:0, 4, 5 | RX nibble, TX ready, RX valid | Same. Output bits 7:6 are fixed at binary 10. Read errors through MMIO |
| Peer outputs 9:8, 10, 11 | TX bits, TX valid, RX ready | TXD[1:0], TX_EN, RX terminal marker for the host |
| Peer inputs 13:12, 14, 15 | RX bits, RX valid, TX ready | RXD[1:0], CRS_DV, RX_ER |

Transfer host nibbles least significant first. Hold a valid TX nibble until accepted. Each stream queue has four entries. Generic peer transfers require valid and ready on the same rising edge. A MAC peer cannot be backpressured. At 100 Mbit/s each dibit lasts one clock and at 10 Mbit/s it lasts ten. The host must keep up with one nibble every two or twenty clocks respectively during the body.

V9.3 framed RX accepts 8 through 15 consecutive 0x5 nibbles followed by 0xD, counting the low nibble of the start delimiter among the 5s. The range is a receiver policy for this prototype. The PL cable fixture exposed twelve 5s at 10 Mbit/s. A full prefix has fifteen. The first nibble after 0xD is the low nibble of the destination address. Start byte packing there, even if the prefix had an odd nibble count. A host that skips exactly eight bytes will misread shortened prefixes. No missing nibbles are inserted. The raw modes and TX waveform are unchanged.

A valid delimiter aligns both the CRC and the 64–1,518 byte size check, which includes the FCS. An earlier malformed symbol stays latched even if a delimiter appears later. A valid body cannot cure a prefix error. A shortened prefix alone cannot turn an undersized frame into a valid one. Validate the terminal flags before accepting data. The new public-pin case removes the first three 0x5 nibbles from an otherwise identical minimum frame and requires 141 actual data nibbles and a clean terminal at each rate.

In framed mode send the body starting at the destination address. Hardware adds preamble, delimiter, minimum body padding and FCS. On receive, drain the complete stream including preamble and FCS. When RX valid and the terminal marker are both high, interpret the nibble as flags for malformed frame (bit 3), bad FCS (2), dropped data (1) and RX_ER (0). Consume this entry too. Buffer received data externally until a clean terminal arrives. A full queue can lose the marker. Use timeouts and inspect sticky errors. After TX underflow the MAC discards host data until a qualified valid final nibble arrives. Resend a complete frame after recovery. The chip does not automatically retry frames or reassemble objects.

See [test/peer.py](../test/peer.py) for edge sequences and [test/test.py](../test/test.py) for CRC rejection, restart and the remapped handoff. A physical Ethernet link requires a compatible external PHY, a common reference clock and separate timing and interoperability checks.
