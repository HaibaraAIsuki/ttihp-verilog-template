# Removing a software bottleneck from the 2+2 comparison

The original pair experiment used 118 ordinary PPE instructions and
different SPI clocks on the two engine types. It measured the performance
of those programs with their schedules. To isolate the effect of B601
on PPE2 and PPE3, repeat the experiment with the **unmodified reference
RTL** and faster ordinary programs. The two ordinary lanes still serve
only addresses 0 through 3, with the four values 55, AA, 00 and FF in
hex. All tests keep PPE0 and PPE1 in the enhanced profile.

## Programs and cost

* [The original control](../../../programs/v10/spi_standard.ppe) uses a
  short decision tree. The CPU loop writes eight words per pass.
* [The 142-word control](tuned.ppe) stages the latch byte before CS,
  shifts a zero before classifying the first seven opcode bits and
  decodes the last two address bits in separate paths. Each path issues
  the first TXBIT locally. A CS test alternates with SCK polling.
* [The 205-word control](dense.ppe) tests for a falling SCK on multiple
  adjacent clocks near the expected data turn. It checks CS between
  bursts. This spends more instruction storage and delays recognition
  of some aborts. Its instruction constants are part of the program.
  Changing the data requires rebuilding the program. In V10, the
  [99-word enhanced program](../../../programs/v10/spi_fast.ppe)
  serves 128 values from the upper half of each private SRAM. An image
  update still requires a new seal on either implementation.

The [builder](build.py) reuses the V10 assembler, ROM image and original
pair loader. It regenerates the loop size, tail and execution limit in
a temporary directory and retains the MMIO order. The binary limit is
3,584 bytes. The boot transfer is always 8,196 wire symbols. Each of
the nine combinations below booted on the released RTL, checked every
append and produced the expected 512 replies. The MMIO transaction
digest is invariant across unrolls within each row.

| Ordinary words per engine | MMIO requests | GO to FIRE at unroll 8 | At 16 | At 32 | Bytes at 32 |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 118 | 792 | 9,294 | 9,041 | 8,591 | 3,416 |
| 142 | 840 | 9,831 | 9,532 | 9,400 | 3,080 |
| 205 | 966 | 11,249 | 10,898 | 10,744 | 3,316 |

At the same four-channel SPI clock ratios, compare the 205-word program
at unroll 32 to V10 at unroll 64. The latter supplies four ordered stores
from each CPU read, programs 256 words per lane and reaches FIRE in
9,917 clocks. These are measurements between internal program events
in an RTL replay. External boot, peer scheduling and host latency are
outside the interval. No claim of globally optimal software is made.

## Pin-level results

[The sweep](characterize.py) adapts the
[phase observer](../../../verification/v10/spi/sweep.cpp) to select
the ordinary engine and a four-address domain. Other changes omit the
unsupported B601 command and accept a short image. All programs were
tested at ten ratios and 11,460 cases per ratio. The data set retains
the failed trials. The original 7/4 READ schedule has no READ errors
but 35 status failures in the wider suite. The 142-word control passes
6/4 and fails 195 cases at 5/4. The 205-word program passes 5/4 and 6/4
and fails 380 cases at 4/4. The tested 5/4 and 6/4 minimum data setup
is 11 and 31 ns respectively for both the 205-word and enhanced programs.
The largest observed release latencies after an abort were 169 and 149 ns
for the 205-word program, and 89 ns in each case for V10. These are sampled
digital observations. They do not establish analog margins or a general
guarantee for all clock sequences.

## Hardware and reproduction

The comparison uses the [same wrapper](../../../verification/v10/performance/board.v)
as matched V10. It checks the entire 320-byte report on each long run,
including four ordered signatures, clock counts, overlap, OE and error
diagnostics. Separate Pi wall-clock measurements vary. The short capture
runs store 393,216 physical feedback bytes, including deliberate failures.
The long transfers retain counters and ordered signatures. The smaller
status, write-latch and abort experiments use the phase observer.

Use a checkout of the [reference](https://github.com/HaibaraAIsuki/ttihp-verilog-template/tree/31c4024ff537c6acdb2c0fb8d26d564d4a80f3fa)
as `REF`. From the V10 root, use Python 3.12 with assertions, Icarus,
Verilator, a C/C++ compiler and the RISC-V compiler used by
[the firmware builder](../../../programs/v10/README.md).

```sh
C=experiments/v10/control
python3 -IB "$C/build.py" /tmp/dense-control
python3 -IB "$C/characterize.py" /tmp/control-replay --reference "$REF"
python3 -IB "$C/check.py" --simulate --reference "$REF"
```

The last command without arguments replays the archived reports with
only Python and a host C compiler. The [records](../../../evidence/v10/control)
contain the phase and launch results, measurement packets, compressed
capture bytes and independent simulated pin decodes. To reproduce the
FPGA build use the pair top in the [fixture instructions](../../../verification/v10/performance),
the 205-word program with unroll 32, and placement seed 2. The initial
placement yielded 49.34 MHz and was excluded. The selected routing estimate
was 55.19 MHz. The physical test used 50 MHz. No external master speed or
fabricated-chip frequency is inferred.
