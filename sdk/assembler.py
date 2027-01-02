"""PPE-1 assembler. Run python3 sdk/assembler.py INPUT [-o FILE]."""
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


def encode_v1(op, args, labels, length):
    def arg(i, hi, lo=0):
        return number(args[i], hi, lo)

    def target():
        addr = labels[args[0]] if args[0] in labels else arg(0, 63)
        if addr > 63:
            raise AssemblyError(f"branch target {addr} exceeds the six-bit address field")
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


def encode_v2(op, args, labels, length):
    if op == "BRPIN":
        if len(args) != 3:
            raise AssemblyError("BRPIN expects a lane, level and target")
        lane, level = number(args[0], 3), number(args[1], 1)
        dest = encode_v1("JUMP", args[2:], labels, length) & 63
        return 0xd000 | lane << 10 | level << 9 | dest
    if op == "FAIL":
        if args:
            raise AssemblyError("FAIL takes no operands")
        return 0xe000
    return encode_v1(op, args, labels, length)


def encode_v3(op, args, labels, length):
    if op in ("TXGET", "RXPUT"):
        if len(args) != 1:
            raise AssemblyError(f"{op} expects one budget, 1..2047 or FOREVER")
        limit = 2047 if args[0].upper() == "FOREVER" else number(args[0], 2047, 1)-1
        return (0xf000 if op == "TXGET" else 0xf800) | limit
    return encode_v2(op, args, labels, length)


def encode_v4(op, args, labels, length):
    if op == "CHECKPOINT":
        if args:
            raise AssemblyError("CHECKPOINT takes no operands")
        return 0xe001
    if op in ("JUMP", "CALL", "LOOP", "BRPIN"):
        if len(args) != (3 if op == "BRPIN" else 1):
            raise AssemblyError("incorrect number of branch operands")
        dest = labels[args[-1]] if args[-1] in labels else number(args[-1],255)
        if dest >= length:
            raise AssemblyError("branch outside its program")
        prefix = {"JUMP":0x9000,"CALL":0xb000,"LOOP":0x7000,"BRPIN":0xd000}[op]
        if op == "BRPIN":
            prefix |= (number(args[0],3) << 10) | (number(args[1],1) << 9)
        return prefix | dest
    return encode_v3(op, args, labels, length)


def encode_v6(op, args, labels, length):
    if op == "TXFROMRX":
        if args:
            raise AssemblyError("TXFROMRX takes no operands")
        return 0xa101
    return encode_v4(op, args, labels, length)


def encode_v9(op, args, labels, length):
    simple = {"STX": 0xa102, "STY": 0xa103, "TX": 0xa104, "TY": 0xa105,
              "MATCH": 0xa106, "SNAP": 0xa107, "PUBLISH": 0xa108, "CMPX": 0xa109}
    immediate = {"CMP": 0xa200, "LDX": 0xa300, "LDY": 0xa400}
    # A bare SNAP retains its original binary encoding and reads mailbox 1.
    if op == "FRESH" or (op == "SNAP" and args):
        if len(args) != 1:
            raise AssemblyError(f"{op} takes one mailbox number (0..3)")
        return (0xa110 if op == "SNAP" else 0xa114) | number(args[0], 3)
    if op in simple:
        if args:
            raise AssemblyError(f"{op} takes no operands")
        return simple[op]
    if op in immediate:
        if len(args) != 1:
            raise AssemblyError(f"{op} takes one byte")
        return immediate[op] | number(args[0], 255)
    if op == "BEQ":
        return encode_v4("JUMP", args, labels, length) | 0x100
    if op == "TXSIDE":
        if len(args) != 3:
            raise AssemblyError("TXSIDE requires lane, order and clock level")
        number(args[0], 2)
        return encode_v6("TXBIT", args[:2], labels, length) | 8 | number(args[2], 1) << 4
    return encode_v6(op, args, labels, length)


def encode_b601(op, args, labels, length):
    """Lower-page code for the opt-in B601 profile. Table words are data."""
    if not 1 <= length <= 128:
        raise AssemblyError("B601 code must fit in the lower 128 words")
    if op == "GUARD":
        return encode_v4("BRPIN", args, labels, length) | 0x100
    if op == "DISARM":
        if args:
            raise AssemblyError("DISARM takes no operands")
        return 0xa10a
    if op == "LOOKUP":
        if len(args) != 1:
            raise AssemblyError("LOOKUP requires one page number (0 or 1)")
        return 0xa580 | (number(args[0], 1) << 6)
    return encode_v9(op, args, labels, length)


def b601_image(code, table):
    """Pad a lower-page program and attach 128 explicit data words."""
    if not 1 <= len(code) <= 128 or len(table) != 128:
        raise AssemblyError("B601 needs 1..128 instructions and 128 table words")
    words = list(code) + [0] * (128 - len(code)) + list(table)
    if any(not isinstance(w, int) or not 0 <= w <= 65535 for w in words):
        raise AssemblyError("B601 image words must be 16-bit unsigned integers")
    return words


# Keep the Python helper default for scripts reproducing the 64-word revisions.
encode = encode_v3
ENCODERS = {"v1": encode_v1, "v2": encode_v2, "v3": encode_v3, "v5": encode_v4, "v6": encode_v6, "v9": encode_v9, "b601": encode_b601}


def assemble(source, *, encoder=encode, limit=64):
    """Assemble one image, retaining line numbers for validation errors.

    V1 through V3 accept 64 words. The current CLI and resident linker select
    the 256-word encoder for V5 and V6.
    """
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
    if not 1 <= len(instructions) <= limit:
        raise AssemblyError(f"image has {len(instructions)} words, expected 1..{limit}")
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
    parser.add_argument("--isa", choices=ENCODERS, default="v6",
                        help="validate against the selected core revision (default v6)")
    parser.add_argument("--table", type=Path, help="append 128 hex words to a B601 program")
    args = parser.parse_args()
    if args.table and args.isa != "b601":
        parser.error("--table requires --isa b601")
    try:
        words = assemble(args.source.read_text(), encoder=ENCODERS[args.isa],
                         limit=128 if args.isa == "b601" else
                               256 if args.isa in ("v5", "v6", "v9") else 64)
        if args.table:
            try:
                table = [int(item, 16) for item in args.table.read_text().split()]
            except ValueError:
                raise AssemblyError("invalid hex table word") from None
            words = b601_image(words, table)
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
