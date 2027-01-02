# Controller encoding and redirect checks on ACZ702

Three 50 MHz FPGA builds used the [V10 board fixture](../../v10/board/README.md)
with two boot ROMs. Each ran 32 ordered trials, followed by eight
shuffled passes of 32 trials with Python seed 100403. The host read every
128-byte report twice. All 864 reports matched the corresponding RTL
record byte for byte and passed the semantic checks in [board.py](board.py).
All three builds share the first 16 controls. The fetch build reuses the
redirect images with an extended address monitor.

| Build | Bitstream SHA-256 prefix | Final nextpnr estimate | Simulated reports | FPGA reports |
| --- | --- | ---: | ---: | ---: |
| Encoding | `b415e0fb7d4f` | 64.00 MHz | 32 | 288 |
| Redirect | `35efdcf0e37d` | 62.69 MHz | 32 | 288 |
| Fetch | `e61abdab3556` | 64.08 MHz | 32 | 288 |

## Observations

Each new program sets x1 to 85. The monitor captures the first and last
x1 writes, their count, writes to other nonzero registers, the first
registered PC seen with trap and the number of non-fetch transactions.
The trap PC is an internal observation. No privileged exception CSR is implied.

| ROM and case | Stimulus and expected result |
| --- | --- |
| Both 0–12 | Shared table, mailbox, pad, alignment and bus controls from the base fixture |
| Both 13 | Case 3 with one CRC bit flipped. Loading fails before execution |
| Both 14–15 | Deselect under drive or interrupt the upload. Check the drain sample and subsequent quiet interface |
| Encoding 16–21 | Six FENCE words including `0000008f`, `fff0808f`, `ffff8f8f` and `8330000f`. Only the setup and dependent ADDI write x1. It reaches 86 before EBREAK at PC 12 |
| Encoding 22–31 | Ten rejected words covering FENCE.I, reserved fields, SYSTEM, shift, load, store, JALR and unsupported arithmetic. Trap at PC 4 with x1 still 85 and no subsequent write |
| Redirect 16–29 | Seven JAL and LUI/JALR pairs targeting `1002`, `1802`, `4052`, `4092`, `17fe`, `4006` and `fffffffe` in hexadecimal. Each traps at its target without writing a link. Each LUI writes x2 once |
| Redirect 30–31 | BEQ x1,x1 reaches misaligned `0x1002`. BNE with the same sources falls through to EBREAK at PC 8 |

## Fetch coverage

Every case 16–31 report showed zero non-fetch transactions. In the
original encoding and redirect builds the separate address monitor ran
only during cases 3–12. This left out-of-window instruction fetches
unobserved on the redirect tests.

The [fetch wrapper](fetch.py) extends that monitor to cases 16–31. It
checks the complete unsigned address of every selected bus request
(`soc.issue`) during RUN, including instruction fetches. Report byte 7
bit 5 latches any address at or above 4096, even if the 8-bit counters
wrap. Bit 6 starts set and clears only on an issued instruction fetch
from address zero. Both bits read zero on all 144 physical observations
of these cases. The observed redirects issued no request outside
the 4 KiB program window during RUN. Coverage is limited to these
programs and excludes unissued look-ahead addresses.

Five simulation controls exercise the [passive monitor](glitch.sv) on
the fetch build without altering DUT behavior. They redirect a single
observed PC 4 fetch to `0x4050`, hide the observed fetch at zero, toggle
an address while idle, inject 256 outside fetches with zero low address
bits, or insert one observed store to `0x1000`. The four active faults
change the expected report bytes. The idle glitch leaves every byte
unchanged. These directed trials complement the
[arbitrary-stall safety proof](../stalls/README.md).

## Offline audit and replay

Run from the project root. Both commands operate entirely offline.

```sh
python3 -IB verification/retirement/encoding/check.py
python3 -IB verification/retirement/encoding/check.py --edges /tmp/v10-formal/edges
```

The first command uses the Python standard library to verify the
[archive](../../../evidence/v10/encoding/manifest.json), source identities,
recorded pin checks and restoration results. It decompresses each ROM into
32 records of 4096 transmitted payload bytes followed by two CRC bytes.
It checks each image hash, CRC, instruction sequence and target, rebuilds
the two FPGA memory files for digest comparison, and validates the full
ordered and shuffled reports against simulation.

The second command uses the edge output from `verification/v10/run.sh`,
the RISC-V bare-metal GCC and objcopy tools, and Icarus Verilog. It rebuilds
the shared controls and both ROMs in a temporary directory, verifies their
hashes and reruns all three RTL simulations. Each clean simulated report
must match the archived one and all nine hardware observations for its
case. The replay also reproduces the five separate injection reports.
Running `python3 -IB verification/retirement/encoding/fetch.py` writes
the synthesizable observer to standard output. Only the simulation step
includes the additional glitch module.

## Replay record

On 2027-01-01 the fullG2 run passed both commands above. The second used
`--edges` with the fresh `fullG2/edges` outputs. Python 3.12.3, RISC-V
GCC 13.2.0, GNU objcopy 2.42 and Icarus Verilog 14.0
(`s20260301-1296-ga2f4a3ac1-dirty`) regenerated the inputs and ran the
simulations. All 96 clean reports matched the archived bytes and all
864 FPGA observations. The replay also reproduced all five injected
reports. The manifest pins the 11 RTL files, including the FENCE repair
in `picorv32.v` with SHA-256 prefix `36dc7336bfb3`.

## Physical evidence and limits

At capture, all 11 RTL files, the fixture, the 16 passive taps, ROM files,
synthesized nets and pin features were checked against the three build
directories and logs. Each netlist contained one CPU and distinct running,
profile, table and guard flip-flops for four engines. The pin check covered
25 package pins, four upper UIO feedback paths and the lower UIO input
configuration. The audit reconstructs the 20 ns XDC from the sanitized pin
records. The original netlists and bitstreams are represented by hashes.
Rechecking their internal connectivity requires those local build files.

Each run finished with volatile PL configuration cleared, host boot IDs
unchanged, FTDI attached and the original pin configuration restored.
Identifiers and private paths are omitted. Case 14 host polling first
observed idle after 1333–1445 ns for encoding, 963–1463 ns for redirect
and 1333–1556 ns for fetch.
These intervals include the registered mirror, bias and host polling
after the completion signal. They cannot establish ASIC pad release delay.
