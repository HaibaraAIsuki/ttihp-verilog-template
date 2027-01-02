#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Exercise raw engine command arguments and controller encoding boundaries."""
import argparse
from hashlib import sha256
import os
from pathlib import Path
import random
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
RTL = {
    'picorv32.v': '36dc7336bfb3e30922ca5e85c0a1209dcdf0ef7318d6354f5f76dd5bddca271c',
    'ppe_engine.v': '0c04ee1e44ac1faf134731786d4fc431ce9d50185e615a782c47daf44f7afdbe',
    'ppe_sample_filter.v': '009bd1f12e5613c75c452ef444fc399de45a9ea311f35b0218f919325f509937',
}
SEED = 3310
VECTOR_DIGEST = 'c9417551334a714fcca3b37f113ec7878953d146685c45d32d92f1d32fc2a003'


def vectors():
    rng = random.Random(SEED)
    cases = {}

    def reject(word):
        assert word & 0x707f != 15 and word not in (0x73, 0x100073)
        cases[word] = 0

    # All unimplemented primary opcodes including short and long prefixes.
    implemented = {0x03, 0x0f, 0x13, 0x17, 0x23, 0x33, 0x37, 0x63, 0x67, 0x6f, 0x73}
    for opcode in sorted(set(range(128)) - implemented):
        for tail in (0, 2**25-1, rng.randrange(2**25)):
            reject(opcode | tail << 7)

    # Unsupported funct3 values for the configured RV32I controller.
    for opcode, invalid in [(3, (3, 6, 7)), (15, range(1, 8)), (0x23, range(3, 8)),
                            (0x63, (2, 3)), (0x67, range(1, 8))]:
        for f in invalid:
            for rd in (0, 1, 31):
                for fields in (0, 131071, rng.randrange(131072)):
                    reject(opcode | f << 12 | rd << 7 | fields << 15)

    for rd in (0, 1, 31):
        for rs1 in (0, 1, 31):
            for f in range(8):
                for imm in (0, 1, 2, 0x102, 0x105, 0x302, 0x7b2, 0xc00, 0xc80, 0xfff):
                    word = 0x73 | rd << 7 | f << 12 | rs1 << 15 | imm << 20
                    if word not in (0x73, 0x100073):
                        reject(word)

    # Every illegal pair of funct7 and funct3 for register ALU and immediate shifts.
    for opcode in (0x33, 0x13):
        for hi in range(128):
            for f in range(8):
                if opcode == 0x33 and (hi == 0 or (hi == 32 and f in (0, 5))):
                    continue
                if opcode == 0x13 and (f not in (1, 5) or hi == 0 or (f == 5 and hi == 32)):
                    continue
                reject(opcode | hi << 25 | f << 12 | rng.randrange(32) << 7 |
                       rng.randrange(32) << 15 | rng.randrange(32) << 20)

    for mask in range(4096):
        for rd, rs1 in [(1, 1), (31, 31), (rng.randrange(32), rng.randrange(32))]:
            word = 15 | rd << 7 | rs1 << 15 | mask << 20
            cases[word] = 1
    cases[0x73] = cases[0x100073] = 0  # ECALL and EBREAK are explicit traps.
    assert len(cases) == 14831 and sum(cases.values()) == 12277
    rows = list(cases.items())
    rng.shuffle(rows)
    raw = ''.join(f'{w:08x} {expected}\n' for w, expected in rows).encode()
    assert sha256(raw).hexdigest() == VECTOR_DIGEST
    return raw


def simulate(folder, top, sources, expected, negative=False):
    env = dict(os.environ, TMPDIR=str(folder))
    exe = folder/f'{top}.vvp'
    subprocess.run(['iverilog', '-g2012', '-DPPE_PORTABLE_RAM', '-s', top, '-o', exe,
                    *sources, HERE/f'{top}.sv'], check=True, cwd=folder, env=env)
    result = subprocess.run(['vvp', '-N', exe], cwd=folder, env=env, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, timeout=180)
    if negative:
        assert result.returncode != 0 and 'FATAL:' in result.stdout and expected in result.stdout, result.stdout
        print('PASS detected', expected, flush=True)
    else:
        assert result.returncode == 0 and expected in result.stdout.splitlines(), result.stdout
        print(expected, flush=True)


def run(src, tmp):
    for name, checksum in RTL.items():
        assert sha256((src/name).read_bytes()).hexdigest() == checksum, name
    engine = src/'ppe_engine.v'
    filt = src/'ppe_sample_filter.v'
    cpu = src/'picorv32.v'
    path = tmp/'vectors.txt'
    path.write_bytes(vectors())
    simulate(tmp, 'engine', [engine, filt], 'PASS 255 high bytes with legal and rejected queue and stop controls')
    simulate(tmp, 'controller', [cpu], 'PASS 14831 words 12277 fences 2554 trapping candidates')

    # Require the exact failure diagnostic. Compilation or timeout cannot satisfy a control.
    def mutate(original, before, after):
        text = original.read_text()
        assert text.count(before) == 1
        revised = tmp/original.name
        revised.write_text(text.replace(before, after))
        return revised

    for original, replacement, failure in [
        ('arg[15:8] == 0 && tx_ready', 'tx_ready', 'command 8 argument 015a fault 0 expected 1'),
        ('arg == 0 && rx_valid', 'arg[7:0] == 0 && rx_valid', 'command 9 argument 0100 fault 0 expected 1'),
    ]:
        bad = mutate(engine, original, replacement)
        simulate(tmp, 'engine', [bad, filt], failure, negative=True)

    bad = mutate(cpu, 'latched_store <= !instr_fence;', 'latched_store <= 1;')
    path.write_text('0000808f 1\n')
    simulate(tmp, 'controller', [bad], 'unexpected writeback 0000808f', negative=True)
    bad = mutate(cpu, "instr_lb    <= is_lb_lh_lw_lbu_lhu && mem_rdata_q[14:12] == 3'b000;",
                 "instr_lb    <= is_lb_lh_lw_lbu_lhu && (mem_rdata_q[14:12] == 0 || mem_rdata_q[14:12] == 3);")
    path.write_text('00003003 0\n')
    simulate(tmp, 'controller', [bad], 'unexpected data request 00003003', negative=True)


def main():
    if not __debug__:
        raise SystemExit('Enable Python assertions.')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--src', type=Path, default=HERE.parents[2]/'src', help='production RTL directory')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as directory:
        run(args.src.resolve(), Path(directory).resolve())


if __name__ == '__main__':
    main()
