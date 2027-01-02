#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Derive the range-checking observer and inject simulation-only monitor faults."""
from pathlib import Path
import re
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BENCH = ROOT/'verification/v10/board'


def wrapper():
    base = (BENCH/'board.v').read_text()
    reset = '            errors<=0; reads<=0; writes<=0; first_addr<=0; last_addr<=0;'
    monitor = '                if(id>=3 && id<=12) begin'
    assert base.count(reset) == base.count(monitor) == 1
    base = base.replace(reset, """            // Bit 6 requires a real instruction fetch at address zero.
            errors<=id[4] ? 8'h40 : 8'h00;
            reads<=0; writes<=0; first_addr<=0; last_addr<=0;""")
    return base.replace(monitor, """                // Cases 16..31 also exercise the address monitor. Check
                // every accepted request, independent of instruction tag.
                // Bit 5 remains set even if the 8-bit counts wrap.
                if(id[4] && mon_issue) begin
                    if(mon_fetch && mon_addr==0) errors[6]<=0;
                    if(mon_addr>=4096) errors[5]<=1;
                end
                if((id>=3 && id<=12) || id[4]) begin""")


def prepare(directory):
    bench = directory/'watch'
    bench.mkdir()
    (bench/'board.v').write_text(wrapper())
    for n in ('tb.sv', 'simulate.sh', 'taps.ys'):
        shutil.copyfile(BENCH/n, bench/n)
    return bench


def inject(bench, images):
    # glitch.sv is a separate simulation top. The synthesis build sees only board.v.
    sources = [*sorted((ROOT/'src').glob('*.v')), bench/'board.v', bench/'tb.sv', HERE/'glitch.sv']
    subprocess.run(['iverilog', '-g2012', '-DSIM', '-DSIM_TAPS', '-DPPE_PORTABLE_RAM',
                    '-s', 'tb', '-s', 'glitch', '-o', 'glitch.vvp', *sources], cwd=images, check=True)
    result = subprocess.run(['vvp', '-N', 'glitch.vvp', '+lower=16', '+upper=20'],
                            cwd=images, check=True, text=True, stdout=subprocess.PIPE)
    return [s for s in result.stdout.splitlines() if s.startswith('DATA ') or s.endswith(' PASS')]


def check_injections(lines, normal):
    # All untouched bytes must equal the clean RTL result, including the CPU writes and trap PC.
    faults = {
        16: {7: 32, 12: 1, 14: 80, 15: 64, 18: 80, 19: 64},  # one fetch at 0x4050
        17: {7: 64},                                          # no visible fetch at zero
        18: {},                                               # address toggled while idle
        19: {7: 32},                                          # wrap all eight read count bits
        20: {7: 32, 11: 15, 13: 1, 15: 16, 19: 16, 126: 1},  # one write at 0x1000
    }
    assert lines[-3::2] == ['GLITCH PASS', 'SIM PASS']
    tests = [s for s in lines if s.startswith('DATA ')]
    assert len(lines) == 7 and len(tests) == 5
    for (i, updates), row in zip(faults.items(), tests):
        match = re.fullmatch(f'DATA {i} '+r'([0-9a-f]{256})', normal[i])
        assert match
        expected = bytearray.fromhex(match[1])
        for pos, value in updates.items():
            assert not expected[pos]
            expected[pos] = value
        assert row == f'DATA {i} {expected.hex()}', i


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions.')
    sys.stdout.write(wrapper())
