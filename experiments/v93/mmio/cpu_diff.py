# SPDX-License-Identifier: Apache-2.0
"""Run the same RV32I image on the released and candidate TT tops.

Usage: python3 -IB cpu_diff.py --out NEW_DIRECTORY RELEASE_TREE CANDIDATE_TREE ...
This simulation uses Icarus and GNU RISC-V binutils. No PDK or board required.
"""
import argparse
import binascii
import collections
import hashlib
from pathlib import Path
import random
import subprocess

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--out", type=Path, required=True)
parser.add_argument("--seed", type=int, default=930026)
parser.add_argument("trees", type=Path, nargs="+")
args = parser.parse_args()
if not __debug__ or len(args.trees) < 2:
    raise ValueError("Need a control and a candidate with Python assertions enabled")
out = args.out.resolve()
out.mkdir(parents=True)
here = Path(__file__).resolve().parent
rng = random.Random(args.seed)
asm = [".text", ".option norvc", "lui t0,4"]
expected = []
reads = []
stream = False


def access(op, offset, value=0, *, launches=0, check=None):
    address = 0x4000 + (offset & ~3)
    if op != "lw":
        asm.append(f"li t1,{value}")
    asm.append(f"{op} t1,{offset}(t0)")
    strobes = {"lw": 0, "sb": 1 << (offset & 3), "sh": 3 << (offset & 2), "sw": 15}[op]
    actual = {"lw": None, "sb": (value & 255)*0x01010101,
              "sh": (value & 65535)*0x00010001, "sw": value}[op]
    target = 1 << ((offset-128)//4) if op=="sw" and 128<=offset<144 and not stream else 0
    arm = int(op=="sw" and offset==40)
    fire = int(op=="sw" and offset==44)
    expected.append((address, strobes, actual, target, arm, fire, launches))
    if op=="lw":
        reads.append((address, check))


def route(mode):
    global stream
    for j in range(16):
        # Four leased UIO outputs, one per engine. No physical board is used.
        access("sw", 192+4*j, 0x100+64*(j-8) if 8<=j<12 else 0)
    access("sw", 28, mode)
    access("lw", 28, check=1 if mode==1 else 3)
    stream = mode == 2


def ack_error():
    access("lw", 16, check=1)
    access("sw", 16)
    access("lw", 16, check=0)


# Every lane receives a different constant mailbox publication and a pulse.
route(1)
for i in range(4):
    reg = 128+4*i
    words = [0xa310+i, 0xa420+i, 0xa108, 0x2111, 0x1002, 0]
    crc = binascii.crc_hqx(b"".join(w.to_bytes(2,"big") for w in words),65535)
    for value in [0x10000, 0x30000, *(0x20000+w for w in words), 0xd0000+crc]:
        access("sw", reg, value)
access("sw",40,15)
access("lw",40,check=255)
# Byte, halfword and read traffic must not consume the armed mask.
for reg in (128,132,136,140,40,44):
    for j in range(4):
        access("sb",reg+j,1)
    for j in (0,2):
        access("sh",reg+j,1)
    access("lw",reg)
access("lw",40,check=255)
access("sw",44,1,launches=15)
for i in range(4):
    access("lw",48+4*i,check=0x11020+257*i)
access("lw",44,check=0x11121)
# Addressed-member cancellation and a rejected stale trigger.
access("sw",40,4)
access("sw",136,0x400a5)
access("sw",44,1)
ack_error()
# Non-member traffic leaves the original mask in place.
access("sw",40,5)
access("sw",140,0x4005a)
access("sw",44,1,launches=5)
access("lw",16,check=0)
# Back-to-back stores, intervening reads, and all four invalid aliases.
asm.append("li t1,0x400c3")
for i in [3,2,1,0,2,0]:
    access("sw",128+4*i,0x400c3)
    del asm[-2]  # one reused operand register, consecutive stores
for i in range(4):
    access("sw",144+4*i,0x10000)
    ack_error()
# Seeded directed-random traffic across write masks, read aliases and lanes.
for _ in range(120):
    reg = rng.choice([40,44,128,132,136,140,144,148,152,156])
    op = rng.choice(["lw","sb","sh","sw"] if reg>=128 else ["lw","sb","sh"])
    byte = rng.randrange(4) if op=="sb" else rng.choice([0,2]) if op=="sh" else 0
    access(op,reg+byte,0x40000+rng.randrange(256))
access("sw",16)
access("sw",28,0)
route(2)
for i in range(4):
    access("sw",128+4*i,0x10000)
    ack_error()
access("sw",40,15)
access("sw",44,1)
ack_error()
access("sw",28,0)
stream = False
for i in range(4):
    # The stream-blocked CLEAR commands must have left sealed images intact.
    access("lw",64+4*i,check=0x820002)
    access("sw",128+4*i,0x10000)
    access("lw",64+4*i,check=0x20000)
access("sw",4)
# High address aliases deliberately set bad without causing any command.
asm += ["lui t0,0x14","li t1,0x40042","sw t1,128(t0)","sw t1,40(t0)","sw t1,44(t0)",".word 0"]
(out/"program.s").write_text("\n".join(asm)+"\n")


def run(cmd, log=None):
    subprocess.run(cmd, check=True, cwd=out, stdout=log, timeout=90)


run(["riscv64-unknown-elf-as","-march=rv32i","-mabi=ilp32","-o","program.o","program.s"])
run(["riscv64-unknown-elf-objcopy","-j",".text","-O","binary","program.o","program.bin"])
raw = (out/"program.bin").read_bytes()
assert len(raw)<=4096
raw = raw.ljust(4096,b"\xa5")
wire = b"".join(raw[i:i+4][::-1] for i in range(0,4096,4))
crc = binascii.crc_hqx(wire,65535)
(out/"boot.hex").write_text("".join("8"+n+"\n" for n in wire.hex())+"".join("9"+n+"\n" for n in f"{crc:04x}"))
print("seed",args.seed,"CPU image",hashlib.sha256(raw).hexdigest())
print("strobes",dict(collections.Counter(row[1] for row in expected)))

for i,tree in enumerate(args.trees):
    root = tree.resolve()
    sources = [root/"src"/f for f in (root/"test/sources.txt").read_text().splitlines()]
    # Icarus cannot name implicit generate blocks from the testbench.
    # Give the existing scope an explicit name in a disposable copy only.
    original = root/"src/owned.v"
    owned = original.read_text()
    marker = "if(i<N) begin"
    assert owned.count(marker)==1
    probe = out/f"owned{i}.v"
    probe.write_text(owned.replace(marker,marker+": genblk1"))
    sources[sources.index(original)] = probe
    exe = f"cpu{i}.vvp"
    run(["iverilog","-g2012","-DPPE_PORTABLE_RAM","-s","cpu_diff","-o",exe,*sources,here/"cpu_diff.sv"])
    trace = out/f"cpu{i}.log"
    with trace.open("wb") as f:
        run(["vvp","-N",exe], f)
    rows = trace.read_text().splitlines()
    tx = [row.split()[1:] for row in rows if row.startswith("TX ")]
    rd = [row.split()[1:] for row in rows if row.startswith("RD ")]
    assert len(tx)==len(expected), (len(tx),len(expected))
    assert len(rd)==len(reads), (len(rd),len(reads))
    for j,(values,want) in enumerate(zip(tx,expected)):
        assert all(v is None or int(s,16)==v for s,v in zip(values,want,strict=True)), (j,values,want)
    for j,((addr,data),(target,check)) in enumerate(zip(rd,reads)):
        assert int(addr,16)==target and (check is None or int(data,16)==check), (j,addr,data,target,check)
    count, = [int(row.split()[1]) for row in rows if row.startswith("DONE ")]
    assert sum(row.startswith("PIN ") for row in rows)==2*count
    normalized = [row for row in rows if row.startswith(("BUS ","PIN ","TX ","RD "))]
    if i==0:
        reference=normalized
    elif normalized!=reference:
        j=next((j for j,(a,b) in enumerate(zip(reference,normalized)) if a!=b),min(len(reference),len(normalized)))
        raise AssertionError((tree,j,reference[j:j+3],normalized[j:j+3]))
    print("PASS",tree,len(tx),"MMIO accesses",len(rd),"reads",2*count,"pin edges",
          hashlib.sha256("\n".join(normalized).encode()).hexdigest(),flush=True)
