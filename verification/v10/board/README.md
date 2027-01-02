# Directed regression on ACZ702

The 50 MHz fixture boots one production top. Hardware was loaded through
volatile JTAG. [taps.ys](taps.ys) connects passive monitor inputs after
flattening. These observe the CPU issue, address, strobes and mode, engine
faults, the reader's mailbox result, register writeback, PC and trap. Simulation uses the same paths.
The 128-byte record per trial is read twice through an eight-bit report port.
The fixture never substitutes a memory response or an instruction.

```sh
python3 -IB verification/v10/board/check.py
python3 -IB verification/v10/board/check.py --edges /tmp/v10-formal/edges \
    --reference /path/to/31c4024
```

The first command decodes both [sets of records](../../../evidence/v10/board).
The second also regenerates the images and repeats both RTL simulations.
Omit the reference argument to simulate only V10. Use the release source
tree at commit `31c4024ff537c6acdb2c0fb8d26d564d4a80f3fa`.
Each revision ran one ordered pass followed by eight permutations using
Python seed 100403. Each physical record must match all 128 simulated bytes.
The decoder also checks semantic expectations independently.

| Case | Stimulus | Observation |
| --- | --- | --- |
| 0 | Table boundary and guard coincidence | Drive widths and terminal fault on each supported lane |
| 1 | Writer fault and normal END | Reader payload, validity and freshness |
| 2 | Direct and leased UIO | Data during eight direction releases |
| 3, 10–12 | Aligned, byte and unmapped controls | CPU bus strobes, address, wide mode and status |
| 4–9 | Misaligned SH, SW, LH and LW | Reads and writes before trap, including write aliases |
| 13 | Corrupt CRC | Rejection without execution |
| 14–15 | Deselect on drive or during upload | First drain sample and subsequent quiet interface |
| 16–19, 31 | JAL or JALR to PC 2 or 6, including x1 alias | x1 write count, link value and trap PC |
| 20–21 | Aligned jump to PC 12, then EBREAK | x1 must change from 85 to 8 |
| 22–23 | Misaligned jump to x0 | Discarded link, x1 remains 85 |
| 24–29 | All six taken conditional branches with offset 2 | Trap PC 6, no link |
| 30 | Untaken BEQ with offset 2 | PC 8 at the EBREAK |

Each jump case initializes x1 to 85. The physical observer samples actual
write intent, destination and value, plus the first PC observed at trap.
The final 16 bytes give first and last x1 data, trap PC (little-endian
32-bit values), x1 write count, trap seen, data access count and other
nonzero register writes. The formal proof also compares the actual
register array. The PC is the core's registered PC at the trap signal,
not a privileged exception PC CSR.

Only an auxiliary registered mirror drives physical UIO contacts in this
fixture. SETTLE lines give the Pi polling times after it recognized the
completion code. They include the mirror, bias and host polling. They cannot
measure the ASIC pad release delay. The digital DUT checks use clocked
samples inside the FPGA. The [separate monitor](../monitor) checks a
public-port-only trace without the internal taps.
