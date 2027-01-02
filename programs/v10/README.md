# Four independent SPI targets

Run the following from the repository root with Python 3.10 or newer and
the bare-metal RV32I toolchain. Use a new output directory.

```sh
python3 -IB programs/v10/build.py /tmp/ppe-images --with-pair
python3 -IB verification/v10/software/test_images.py
```

The [builder](build.py) emits each controller ELF, raw program, boot symbols,
private engine words and a summary of sizes and CRCs. The engine CRC covers
big-endian bytes within each 16-bit word. The host CRC covers all 4,096
bytes after padding and conversion of each little-endian RV32I word to
upload order. Send all 8,196 symbols in the boot file before GO. Program
space below the reserved stack is 3,584 bytes. See the
[boot contract](../../docs/Programming.md).

| Folder | Controller schedule | Engine program |
| --- | --- | --- |
| serial | Upload each lane in turn | [97 words](spi_read.ppe) on each engine |
| interleaved | Read one prepared command and issue it to all four ports | Same 97 words |
| unrolled | Inline four writes and unroll 64 iterations | Same 97 words |
| fast | Use the unrolled path and preload status data | [99 words](spi_fast.ppe) on each engine |
| pair | Use separate loops for the two programs | 99 words on PPE0 and PPE1, [118 ordinary words](spi_standard.ppe) on PPE2 and PPE3 |

Use `fast/enh4.boot` for V10 and `pair/enh2.boot` for the 2+2 control.
The enhanced program uses one fixed 128-entry [ROM](rom.hex) per engine,
with bit 8 set for every byte. The fast program relies on that dense
validity mask. A sparse table needs its own invalid-entry path. The ordinary
program implements the first four addresses for the comparison.

The route for engine *i* uses physical inputs 3*i*, 3*i*+1 and 3*i*+2
for active-low select, clock and MOSI. Inputs 0–7 are UI0–7. Inputs 8–11
are UIO0–3. MISO is UIO(4+*i*). Connect independent targets only after
checking the lease, the board voltage and the idle state of external drivers.

Use mode 0 and MSB first. For a single READ, assert select, send 03 hex,
send a 16-bit address from 0 through 127, clock one return byte and release
select. Keep a gap between requests. The latch commands 06 and 04 hex
change status bit 1. They do not write the ROM. See the
[sampling experiment](../../verification/v10/spi) and the
[FPGA results](../../verification/v10/performance) before choosing a clock.
The fastest tested shape leaves little tolerance for an earlier sample.

The [controller](loader.c) checks each status and the group arm before a
single trigger. Its subsequent scratch loop keeps the CPU active during
the transfer test. The four targets execute independently. The compiler
must preserve volatile MMIO order. This program assumes exclusive ownership
and a fresh, accepted boot.

## Optional controller wait loop

```sh
python3 -IB programs/v10/wait.py /tmp/ppe-wait
```

Send `/tmp/ppe-wait/enh4.boot` with the same framing and pins. After the
successful trigger, the [alternative loop](wait.S) issues eight shifts
into x0 and jumps back. The software no longer checks scratch RAM in the
background. The clock and CPU remain active. There is no new sleep
instruction or wake interface. Reset and reload are unchanged.

[The builder](wait.py) checks the exact original image hash before
updating the 36-byte success path. It emits a matching ELF, binary,
boot stream, private image and summary, checks the resulting binary
against the tested version and recalculates the boot CRC. The ordinary
fast build keeps the scratch test. See [the two CPU
proofs](../../verification/initial/README.md) and [power
method](../../verification/implementation/README.md).
