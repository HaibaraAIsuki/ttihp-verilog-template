# V10 post-launch wait loop on ACZ702

The main program exercises scratch memory after FIRE. The optional
[wait image](../../../programs/v10/wait.py) replaces 36 bytes of host text
at PC 0x69c with eight shifts writing x0 and a jump. Its wire-image CRC
is 0x3807. The shifts use the iterative shifter. Host interrupts, polling
and background software would require separate measurements.

## Reproduce the analysis

From the repository root run `python3 -IB experiments/v10/wait/check.py`.
Append `--simulate` with the RISC-V GNU tools and Icarus installed to rebuild
the image and replay eight short RTL cases. The checker validates the
RTL, wrapper, input schedules, elapsed ticks, per-lane oracle, independent
GPIO timing, injected faults, pad bytes and archived digests. It reads
the [wait and repeat records](../../../evidence/v10/performance/wait) and
[original expanded run](../../../evidence/v10/performance/full).

The two builds share the same wrapper, pin assignments, RTL, clock
constraints and 50 MHz clock. The reported route estimate for both is 59.64 MHz.
The [FASM comparison](../../../evidence/v10/performance/wait/init.json)
records both file hashes and all five changed block RAM initialization
fields. Bitstreams and full FASM files are local build products.

## Measurements on 2027-01-01 UTC

The [board fixture](../../../verification/v10/performance/README.md)
exercises all 128 addresses on all four engines. Payload rates include
the gaps in each FPGA counter window. Each row gives the measurement
on each program separately. The two programs produced identical results.

| Low + high clocks | Bytes per image | FPGA ticks | Bytes/s | Bad groups |
| --- | ---: | ---: | ---: | ---: |
| Peak, 5 + 4 | 134,217,728 | 12,079,595,520 | 555,555.556 | 0 |
| Reserve, 6 + 4 | 134,217,728 | 13,153,337,344 | 510,204.082 | 0 |

Sampling one 20 ns tick earlier produced at least one error in every
peak group. The reserve setting also passed that earlier sample.

Of the 189 paired 320-byte reports, 155 agree byte for byte. All 34
differing reports already have failing groups on both images. The
differences are confined to lane signatures and pad error counts.
All other fields agree, including the early checks and fault diagnoses.

| Test set | Differing reports | Affected lanes |
| --- | ---: | --- |
| Timing grid | 12 | PPE0, PPE1 |
| Boundary cases | 19 | PPE0, PPE1 |
| Pad captures | 2 | PPE1 |
| Short RTL controls | 1 | PPE1 |

The 4 + 4 overspeed control named `fast` failed all 128 groups on
both images. The two hardware reports differ only at byte 162, in the
PPE1 signatures `d36d5c4d` and `d36f5c4d`. The counts agree, including 126
internal data errors and 126 pad errors on PPE1. Against the common RTL
report, each hardware report differs at bytes 160–163 and 172. The last
PPE1 pad byte was `c1` on both images and `41` in RTL. The signature
combines address, output enable, internal data and pad data. That
signature alone cannot isolate the physical origin of a difference.

PPE0 signatures also differ on three failing boundary cases (`c2_6`,
`c2_7`, `c4_2`) and one failing grid case (`l4h3`). Every one of the
8,192 groups failed in each of those tests on both images. All 15
injected fault diagnoses and the other seven short controls agree.

The ten capture cases have 655,360 pad bytes per image. All eight
nominal cases agree byte for byte. The following two 6.25 MHz controls
fail on both images.

| Low + high clocks | Differing bytes | Affected lanes |
| --- | ---: | --- |
| 4 + 4 | 99 | PPE1 |
| 5 + 3 | 42 | PPE1 |

## Repeated captures

The same two bitstreams were reloaded in order, stress followed by wait.
The four cases ran eight times per image, rotating the first case each
round. Two reads of each capture memory agreed. The byte differences
below give the minimum and maximum over 28 pairs within an image.
Each capture contains 65,536 bytes. Affected lanes also refer to the
within-image comparisons.

| Low + high clocks | Image | Distinct captures | Differing bytes | Affected lanes |
| --- | --- | ---: | ---: | --- |
| 5 + 4 | Stress | 1 | 0 | None |
| 5 + 4 | Wait | 1 | 0 | None |
| 6 + 4 | Stress | 1 | 0 | None |
| 6 + 4 | Wait | 1 | 0 | None |
| 4 + 4 | Stress | 8 | 69–95 | PPE1 |
| 4 + 4 | Wait | 8 | 65–114 | PPE1 |
| 5 + 3 | Stress | 8 | 9–28 | PPE1 |
| 5 + 3 | Wait | 8 | 12–32 | PPE1 |

All nominal repeats agree with the original stress image. Every group
at both overspeed settings has at least one error.
Repeated captures varied on PPE1 even with unchanged firmware.
The trials cannot isolate the physical cause or establish operation at
6.25 MHz. The measured payload rate at the two nominal settings was
unchanged. Power figures in the implementation review are ASIC estimates.
The FPGA fixture measured function and timing without a rail power meter.

Programming was volatile. After each run the PL was unconfigured. The
PS and Pi boot identities, original Pi pin state and FTDI attachment
were verified.
