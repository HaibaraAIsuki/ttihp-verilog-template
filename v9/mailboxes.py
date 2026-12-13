# SPDX-License-Identifier: Apache-2.0
"""Generate the public-pin V9.1 mailbox fixture with RV32I and four PPE images."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build


def program(reader, word):
    # Every reader first sees its own invalid slot, even on the second launch.
    code = [
        "LDX 255", "LDY 255", f"FRESH {reader}", "BEQ fail",
        f"SNAP {reader}", "BEQ fail", "CALL emit",
        f"LDX {word >> 8}", f"LDY {word & 255}", "PUBLISH",
    ]
    # All four consumers of a given source run at different times.
    for step in range(4):
        source = (reader + step) % 4
        code += [
            f"FRESH {source}", f"BEQ read{step}", "FAIL",
            f"read{step}: SNAP {source}", f"BEQ valid{step}", "FAIL",
            f"valid{step}: FRESH {source}", "BEQ fail", "CALL emit",
        ]
    code += ["SNAP", "BEQ legacy", "FAIL", "legacy: CALL emit"]
    # MB0 changes on the exact edge readers 1..3 capture its preceding word.
    if reader == 0:
        code += ["LDX 0xaa", "LDY 0x55", "PUBLISH", "DELAY 1"]
    else:
        code += ["DELAY 2", "SNAP 0", "BEQ race", "FAIL"]
    code += [
        "race: CALL emit", "FRESH 0", "BEQ next", "FAIL",
        "next: SNAP 0", "BEQ updated", "FAIL", "updated: CALL emit",
        "END", "fail: FAIL",
        "emit: TX", *(["TXBIT 0,MSB"] * 8), "TY", *(["TXBIT 0,MSB"] * 8),
        "DRIVE 1,0,0", "RET",
    ]
    return "\n".join(code)


CLIENT = """
extern "C" unsigned demo(unsigned) {
    static constexpr Image images[] = {p0,p1,p2,p3};
    static constexpr u32 expected[] = {0x1aa55,0x15ac3,0x19669,0x1f00f};
    for(unsigned i=0;i<16;i++)
        io(0xc0+4*i) = i>=8 && i<12 ? 0x100+64*(i-8) : 0;
    io(0x1c)=1;
    if(io(0x1c)!=1) return 1;
    for(unsigned i=0;i<4;i++){
        if(io(0x30+4*i) || Engine(i).load(images[i])!=Error::ok) return 2;
    }
    for(unsigned round=0;round<2;round++){
        io(0x28)=15;
        io(0x2c)=1;
        if(rejected()) return 3;
        for(unsigned i=0;i<4;i++){
            u8 rx;
            if(Engine(i).wait(rx)!=Error::ok || io(0x30+4*i)!=expected[i]) return 4;
        }
        if(io(0x2c)!=expected[1]) return 5;
    }
    Engine(1).park();
    if(io(0x34) || io(0x2c) || io(0x38)!=expected[2]) return 6;
    io(0x88)=0x10000; // CLEAR PPE2
    if(io(0x38) || io(0x30)!=expected[0] || io(0x3c)!=expected[3]) return 7;
    io(0x1c)=0;
    for(unsigned i=0;i<4;i++) if(io(0x30+4*i)) return 8;
    return rejected() ? 9 : 0;
}
"""


if __name__ == "__main__":
    fixture = build.here.parent / "test/mailboxes.hex"
    images = {f"p{i}": program(i, w) for i, w in enumerate((0x1234, 0x5ac3, 0x9669, 0xf00f))}
    with TemporaryDirectory() as stage:
        build.here = Path(stage)
        sequence = build.build("mailboxes", images, CLIENT)
    fixture.write_text("".join(f"{byte:02x}\n" for byte in sequence))
