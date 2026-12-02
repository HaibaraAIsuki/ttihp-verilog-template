"""Assembler extension and continuous UART firmware for experimental revision 3."""
import argparse
from pathlib import Path

from tools import assembler
from tools.programs import delays
from experiments.v2.firmware import encode_v2


def encode_v3(op, args, labels, length):
    if op in ("TXGET", "RXPUT"):
        if len(args) != 1:
            raise assembler.AssemblyError(f"{op} expects a budget from 1..2047 or FOREVER")
        timeout = 2047 if args[0].upper() == "FOREVER" else assembler.number(args[0], 2047, 1) - 1
        return (0xf000 if op == "TXGET" else 0xf800) | timeout
    return encode_v2(op, args, labels, length)


def assemble(source):
    return assembler.assemble(source, encoder=encode_v3)


def uart_tx(bit):
    return f"""# 8N1 continuous transmitter. One GPIO high stop bit per byte when fed.
DRIVE 1, 1, 1
next_byte:
TXGET FOREVER
COUNT 8
DRIVE 1, 0, 1
{delays(bit-1)}
data:
TXBIT 0, LSB
{delays(bit-2)}
LOOP data
DRIVE 1, 1, 1
{delays(bit-4)}
JUMP next_byte
"""


def uart_rx(bit):
    return f"""# 8N1 continuous receiver on lane 1. A false start retries. A bad stop
# or a full receive queue faults at the byte boundary.
idle:
BRPIN 1, 1, idle
{delays(bit//2-1)}
BRPIN 1, 1, idle
COUNT 8
bits:
{delays(bit-2)}
SAMPLE 1, LSB
LOOP bits
{delays(bit-2)}
EXPECT 1, 1
RXPUT 1
JUMP idle
"""


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=["uart_rx", "uart_tx"])
    p.add_argument("--bit-clocks", type=int, default=434)
    p.add_argument("--format", choices=["asm", "hex"], default="hex")
    p.add_argument("-o", type=Path)
    args = p.parse_args()
    if not 8 <= args.bit_clocks <= 16000:
        p.error("bit period must be 8..16000 engine clocks")
    source = (uart_tx if args.mode == "uart_tx" else uart_rx)(args.bit_clocks)
    text = source if args.format == "asm" else "".join(f"{x:04x}\n" for x in assemble(source))
    if args.o:
        args.o.write_text(text)
    else:
        print(text, end="")


if __name__ == "__main__":
    main()
