# SPDX-License-Identifier: Apache-2.0
"""Link PPE-1 programs into a resident SRAM image. Select V6 or the V5 fallback."""
import argparse
import json
from pathlib import Path

from .assembler import AssemblyError, assemble, encode_v4, encode_v6


def link(sources, *, isa="v6"):
    """Pack named source strings. Numeric branch targets are local word offsets."""
    encoders = {"v5": encode_v4, "v6": encode_v6}
    if isa not in encoders:
        raise AssemblyError("select ISA v5 or v6")
    image, segments = [], {}
    for name, source in sources:
        if not name or name in segments:
            raise AssemblyError("program names must be nonempty and distinct")
        base = len(image)
        words = assemble(source, encoder=encoders[isa], limit=256)
        end = base + len(words)
        if end > 256:
            raise AssemblyError("resident image exceeds 256 words")
        for w in words:
            if w >> 12 in (7,9,11,13):
                w = (w & 0xff00) | ((w & 255) + base)
            image.append(w)
        segments[name] = {"first": base, "last": end-1}
    if not image:
        raise AssemblyError("supply at least one program")
    return image, segments


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", type=Path, nargs="+")
    parser.add_argument("--isa", choices=("v5", "v6"), default="v6")
    parser.add_argument("--hex", type=Path, required=True)
    parser.add_argument("--map", type=Path, required=True)
    a = parser.parse_args()
    try:
        words, segments = link(((p.stem,p.read_text()) for p in a.inputs), isa=a.isa)
        a.hex.write_text("".join(f"{w:04x}\n" for w in words))
        a.map.write_text(json.dumps({"words":len(words), "segments":segments},indent=2)+"\n")
    except (AssemblyError,OSError) as e:
        parser.exit(1, str(e)+"\n")


if __name__ == "__main__":
    main()
