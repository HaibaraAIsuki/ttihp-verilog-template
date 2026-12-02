"""Run identical command/response vectors in simulation and over USER1."""
import argparse
import time
from contextlib import closing
from pathlib import Path

WAIT_LOW = 0x1fff   # Timeout after 8192 unsuccessful observations.
WAIT_HIGH = 0x3fff
SHIFT = 0x6000
LOOP = 0x8000
EXPECT = 0xa000
FINISH = 0xc000


def delay(cycles):
    if not 1 <= cycles <= 8192:
        raise ValueError(cycles)
    return 0x4000 + cycles - 1


def uart(bit):
    # Start assertion at half a bit + 1. First shift at 1.5 bits.
    return [WAIT_LOW, delay(bit//2), EXPECT, delay(bit-2), SHIFT,
            LOOP | 3, delay(bit-2), EXPECT | 1, FINISH]


PULSE = [WAIT_HIGH, delay(15), SHIFT, WAIT_LOW, LOOP, FINISH]
RESET = 0x10000000
DONE = 0x50500200
FAULT = 0x50500400


def load(program):
    yield RESET, None
    for insn in program:
        yield 0x20000000 | insn, None


def frame(length, wave, width, idle, expected):
    yield 0x30000000 | (wave & 65535), None
    yield 0x40000000 | (wave >> 16), None
    yield 0x50000000 | length << 16 | idle << 13 | (width - 1), expected


def vectors():
    for width in (434, 5208):
        program = uart(width)
        yield from load(program)
        for byte in range(256):
            # Idle, start, eight data bits, stop and idle padding.
            yield from frame(len(program), 0xfffffc01 | byte << 2, width, 1, DONE | byte)
        yield from frame(len(program), 1, width, 1, FAULT)  # low stop

    yield from load(PULSE)
    for byte in range(256):
        wave = sum((7 if byte & (1 << i) else 1) << (4*i) for i in range(8))
        yield from frame(len(PULSE), wave, 8, 0, DONE | byte)
    yield from frame(len(PULSE), 0, 8, 0, FAULT)  # missing pulse

    for words, length in [([], 0), ([0], 2), ([0xe000], 1),
                          ([0x8001], 1), ([0], 1)]:
        yield from load(words)
        yield from frame(length, 0, 1, 0, FAULT)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--vectors", type=Path)
    parser.add_argument("--configure", type=Path)
    args = parser.parse_args()
    if args.vectors:
        with args.vectors.open("w") as out:
            for cmd, expected in vectors():
                print(f"{cmd:08x} {expected or 0:08x}", file=out)
        return
    from jtag import Link
    with closing(Link()) as link:
        if args.configure:
            link.configure(args.configure)
        link.ir(2)
        count = 0
        for cmd, expected in vectors():
            link.word(cmd)
            if expected is None:
                continue
            time.sleep(0.002)
            actual = link.word(0)
            if actual != expected:
                raise RuntimeError(f"case {count}: got {actual:08x}, expected {expected:08x}")
            print(f"case {count:03d} read={actual:08x} expected={expected:08x}")
            count += 1
        link.word(RESET)
        print(f"PASS {count} FPGA comparisons")


if __name__ == "__main__":
    main()
