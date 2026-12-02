"""PPE-1 assembler. Run python3 -m tools.assembler INPUT [-o FILE]."""
import argparse
from pathlib import Path
import re
import struct


class AssemblyError(ValueError):
    pass


def number(token, limit, minimum=0):
    try:
        value = int(token, 0)
    except ValueError:
        raise AssemblyError(f"expected an integer, got {token!r}") from None
    if not minimum <= value <= limit:
        raise AssemblyError(f"{value} is outside {minimum}..{limit}")
    return value


def encode(op, args, labels, length):
    def arg(i, hi, lo=0):
        return number(args[i], hi, lo)

    def target():
        addr = labels[args[0]] if args[0] in labels else arg(0, 63)
        if addr >= length:
            raise AssemblyError(f"branch target {addr} outside {length}-word image")
        return addr

    arities = {"END": 0, "DELAY": 1, "DRIVE": 3, "WAIT": 3, "SAMPLE": 2,
               "TXBIT": 2, "COUNT": 1, "LOOP": 1, "EXPECT": 2, "JUMP": 1,
               "TXIMM": 1, "TXRELOAD": 0, "CALL": 1, "RET": 0}
    if op not in arities:
        raise AssemblyError(f"unknown mnemonic {op}")
    if len(args) != arities[op]:
        raise AssemblyError(f"{op} expects {arities[op]} operand(s)")
    if op == "END":
        return 0
    if op == "DELAY":
        return 0x1000 | (arg(0, 4096, 1) - 1)
    if op == "DRIVE":
        return 0x2000 | arg(0, 15) << 8 | arg(1, 15) << 4 | arg(2, 15)
    if op == "WAIT":
        return 0x3000 | arg(0, 3) << 10 | arg(1, 1) << 9 | (arg(2, 512, 1) - 1)
    if op in ("SAMPLE", "TXBIT"):
        directions = {"LSB": 0, "MSB": 1}
        if args[1].upper() not in directions:
            raise AssemblyError("bit order must be LSB or MSB")
        return (0x4000 if op == "SAMPLE" else 0x5000) | directions[args[1].upper()] << 2 | arg(0, 3)
    if op == "COUNT":
        return 0x6000 | arg(0, 255, 1)
    if op == "LOOP":
        return 0x7000 | target()
    if op == "EXPECT":
        return 0x8000 | arg(1, 1) << 2 | arg(0, 3)
    if op == "JUMP":
        return 0x9000 | target()
    if op == "TXIMM":
        return 0xa000 | arg(0, 255)
    if op == "TXRELOAD":
        return 0xa100
    if op == "CALL":
        return 0xb000 | target()
    return 0xc000


def assemble(source, *, encoder=encode):
    """Return 1..64 words from assembly source, or raise AssemblyError with line."""
    labels = {}
    instructions = []
    for line_no, line in enumerate(source.splitlines(), 1):
        line = line.partition("#")[0].strip()
        if not line:
            continue
        if ":" in line:
            label, line = (part.strip() for part in line.split(":", 1))
            if not re.fullmatch(r"[a-zA-Z_]\w*", label) or label in labels:
                raise AssemblyError(f"line {line_no}: invalid or duplicate label {label!r}")
            labels[label] = len(instructions)
        if line:
            cmd, *operands = line.replace(",", " ").split()
            instructions.append((line_no, cmd.upper(), operands))
    if not 1 <= len(instructions) <= 64:
        raise AssemblyError(f"image has {len(instructions)} words, expected 1..64")
    words = []
    for line_no, cmd, operands in instructions:
        try:
            words.append(encoder(cmd, operands, labels, len(instructions)))
        except AssemblyError as exc:
            raise AssemblyError(f"line {line_no}: {exc}") from None
    return words


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("-o", "--output", type=Path)
    parser.add_argument("--format", choices=("hex", "bin"), default="hex",
                        help="one 16-bit word per line, or little-endian packed words")
    args = parser.parse_args()
    try:
        words = assemble(args.source.read_text())
    except (AssemblyError, OSError) as exc:
        parser.exit(1, f"{args.source}: {exc}\n")
    if args.format == "bin":
        if not args.output:
            parser.error("binary output requires -o")
        args.output.write_bytes(struct.pack(f"<{len(words)}H", *words))
    else:
        body = "".join(f"{w:04x}\n" for w in words)
        if args.output:
            args.output.write_text(body)
        else:
            print(body, end="")


if __name__ == "__main__":
    main()
