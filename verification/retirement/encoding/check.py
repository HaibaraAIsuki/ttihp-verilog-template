#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Audit three ACZ702 controller regressions and optionally replay RTL from fresh edge inputs."""
import argparse
from binascii import crc_hqx
import hashlib
import json
import lzma
from pathlib import Path
import re
import runpy
import struct
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BENCH = ROOT / 'verification/v10/board'
ARCHIVE = ROOT / 'evidence/v10/encoding'
CONTROL = ARCHIVE.parent / 'board/manifest.json'
WATCH = runpy.run_path(str(HERE/'fetch.py'))
FILES = {'checks.txt', 'rom.xz', 'sim.txt', 'smoke.txt', 'series.txt'}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def load(path):
    return json.loads(path.read_bytes())


def check_design(m):
    assert (m['clock_hz'], m['order_seed'], m['test_cases']) == (50000000, 100403, 32)
    assert set(m['fixtures']) == {'encoding', 'redirect', 'fetch'}
    assert len(m['rtl']) == 11
    assert m['rtl'] == {p.name: digest(p.read_bytes()) for p in (ROOT/'src').glob('*.v')}
    sources = [HERE/'board.py', HERE/'fetch.py', HERE/'glitch.sv'] + [BENCH/n for n in
        ('board.v', 'taps.ys', 'images.py', 'access.S', 'reports.py', 'tb.sv', 'simulate.sh')]
    assert m['sources'] == {str(p.relative_to(ROOT)): digest(p.read_bytes()) for p in sources}
    fixtures = m['fixtures']
    assert len({f['digests']['board.bit'] for f in fixtures.values()}) == 3
    assert fixtures['redirect']['images'] == fixtures['fetch']['images']
    assert fixtures['redirect']['files']['sim.txt'] == fixtures['fetch']['files']['sim.txt']
    for k in ('boot.hex', 'crc.hex'):
        assert len({f['digests'][k] for f in fixtures.values()}) == 2


def check_fixture(path, f, watch=False):
    ids = f['digests']
    assert set(ids) == {'board.v', 'taps.ys', 'board.xdc', 'board.json', 'board.fasm',
                        'board.bit', 'observed.json', 'boot.hex', 'crc.hex'}
    assert all(re.fullmatch('[a-f0-9]{64}', h) for h in ids.values())
    assert f['nextpnr_mhz'] >= 50
    wrapper = WATCH['wrapper']().encode() if watch else (BENCH/'board.v').read_bytes()
    assert ids['board.v'] == digest(wrapper)
    assert ids['taps.ys'] == digest((BENCH/'taps.ys').read_bytes())
    # Rebuild the XDC in recorded port order from the sanitized netcheck.
    lines = path.read_text().splitlines()
    assert lines[:2] == ['PASS passive taps matched',
        'PASS single CPU, four distinct running FFs, profile/table/guard FFs on 4 lanes']
    assert lines[-7:] == [
        "PASS pinned PL bitstream, pin map, XDC, synthesis ports and I/O features {'IBUF': 9, 'IOBUF': 8, 'OBUFT': 8}",
        'PASS async select from one initialized FF driving one inversion only',
        'PASS lower UIO T permanently high, sampled upper pads, hardware stimulus firmware',
        'PASS starting PS, Pi, FTDI and unloaded PL', 'PL configuration DONE',
        'JPROGRAM sent, will check on an independent connection',
        'PASS PS and Pi boot IDs unchanged, PL unconfigured as on arrival, FTDI attached and exact pins restored']
    pins = {'clk': 'IBUF input'}
    for bus, mode in [('ui', 'IBUF input'), ('uo', 'OBUFT output'), ('uio', 'IOBUF inout')]:
        pins.update({f'{bus}[{i}]': mode for i in range(8)})
    feedback = set('4567')
    balls, tiles, xdc = set(), set(), []
    for row in lines[2:-7]:
        pad = re.fullmatch(r'PASS feedback uio\[([4567])\] IOBUF\.O \[\d+\] to pad sampler \[\d+\]', row)
        if pad:
            feedback.remove(pad[1])
            continue
        pin, ball, tile, buf, direction, pull = row.split()
        assert pins.pop(pin) == f'{buf} {direction}' and pull == 'pull=none'
        balls.add(ball)
        tiles.add(tile)
        port = pin if pin == 'clk' else '{' + pin + '}'
        xdc += [f'set_property PACKAGE_PIN {ball} [get_ports {port}]',
                f'set_property IOSTANDARD LVCMOS33 [get_ports {port}]']
        if pin == 'clk':
            assert ball == 'U18'
            xdc.append('create_clock -period 20.0 [get_ports clk]')
    assert len(balls) == len(tiles) == 25 and not pins and not feedback
    assert digest(('\n'.join(xdc)+'\n').encode()) == ids['board.xdc']
    assert ids['board.xdc'] == load(CONTROL)['v10']['digests']['board.xdc']


def check_program(k, data, spec, redirect):
    # Decode the transmitted words independently of the packer's immediates.
    start, op, third, fourth = struct.unpack_from('>4I', data)
    assert start == 0x05500093
    end = 0x00100073
    length = 16
    if not redirect:
        assert op == spec['WORDS'][k-16] and ((op & 0x707f) == 0xf) == (k < 22)
        assert (third, fourth) == (0x00108093, end)
    elif k >= 30:
        assert (op, third) == ((0x7e108fe3 if k == 30 else 0x7e109fe3), end)
        length = 12
    else:
        if k % 2:
            assert op & 0xfff == 0x137 and third & 0xfffff == 0x100e7 and fourth == end
            target = ((op & 0xfffff000) + ((third >> 20) ^ 2048) - 2048) & 0xfffffffe
        else:
            assert op & 0xfff == 0xef and third == end
            rel = (op & 0xff000) | ((op >> 9) & 2048) | ((op >> 20) & 2046)
            target = (4 + rel - ((op >> 31) << 20)) & 0xffffffff
            length = 12
        assert target == spec['TARGETS'][(k-16)//2] and target & 3 == 2
    assert data[length:] == b'\xa5' * (4096-length)


def check_rom(path, f, redirect):
    raw = lzma.decompress(path.read_bytes())
    assert len(raw) == 32*4098
    records = [raw[i:i+4098] for i in range(0, len(raw), 4098)]
    assert {str(i): digest(b) for i, b in enumerate(records)} == f['images']
    controls = load(CONTROL)['images']
    assert all(f['images'][str(i)] == controls[str(i)] for i in range(16))
    assert [i for i, b in enumerate(records) if crc_hqx(b, 65535)] == [13]
    assert records[13] == records[3][:-1]+bytes([records[3][-1]^1])
    assert records[14:16] == [records[0], records[3]]
    spec = runpy.run_path(str(HERE/'board.py'))
    for i in range(16, 32):
        check_program(i, records[i][:-2], spec, redirect)
    boot = '\n'.join(''.join(b[:-2].hex() for b in records))+'\n'
    crc = '\n'.join(b[-2:].hex() for b in records)+'\n'
    assert digest(boot.encode()) == f['digests']['boot.hex']
    assert digest(crc.encode()) == f['digests']['crc.hex']


def check_health(path, rounds):
    lines = [s for s in path.read_text().splitlines() if not s.startswith('DATA ')]
    assert lines[0] == 'PASS UI command and UO walking patterns, UIO input bias'
    assert lines[-2:] == [
        f'PASS {32*rounds} complete hardware measurements, double report readback and disarm',
        'PASS GPIO, UART and Pi health restored']
    assert len(lines) == rounds+3
    for row in lines[1:-2]:
        match = re.fullmatch(r'SETTLE initial=d0 first_idle_ns=(\d+) last_high_ns=(\d+) high=(\d+) samples=(\d+)', row)
        assert match
        idle, last, high, samples = map(int, match.groups())
        assert 0 <= last < idle <= 50000 and last <= 40000 and 0 < high < samples


def review(name, f, tmp, fresh):
    watch = name == 'fetch'
    redirect = name in ('redirect', 'fetch')
    files = FILES | {'glitch.txt'} if watch else FILES
    paths = {n: ARCHIVE/f'{name}-{n}' for n in files}
    assert f['files'] == {n: digest(p.read_bytes()) for n, p in paths.items()}
    check_fixture(paths['checks.txt'], f, watch)
    check_rom(paths['rom.xz'], f, redirect)
    check_health(paths['smoke.txt'], 1)
    check_health(paths['series.txt'], 8)
    cli = [sys.executable, '-IB', HERE/'board.py'] + (['redirect'] if redirect else [])
    sim = paths['sim.txt']
    if watch:
        injections = paths['glitch.txt'].read_text().splitlines()
        WATCH['check_injections'](injections, sim.read_text().splitlines())
    if fresh:
        bench = WATCH['prepare'](tmp) if watch else BENCH
        out = tmp/name
        subprocess.run([*cli, 'pack', tmp/'base', out], check=True)
        assert load(out/'images.json') == f['images']
        for n in ('boot.hex', 'crc.hex'):
            assert digest((out/n).read_bytes()) == f['digests'][n]
        sim = out/'simulation.log'
        with sim.open('wb') as log:
            subprocess.run(['bash', bench/'simulate.sh', ROOT/'src', out], check=True, stdout=log)
        rows = [s for s in sim.read_text().splitlines() if s.startswith('DATA ') or s == 'SIM PASS']
        assert rows == paths['sim.txt'].read_text().splitlines()
        if watch:
            assert WATCH['inject'](bench, out) == injections
    result = tmp/f'{name}.json'
    subprocess.run([*cli, 'edge', sim, '--smoke', paths['smoke.txt'], '--series',
                    paths['series.txt'], '--out', result], check=True)
    reports = load(result)
    assert f['measurements'] == {k: reports[k] for k in ('smoke', 'series')}
    print('PASS', name, 'bitstream', f['digests']['board.bit'][:12], '50 MHz', flush=True)


def main():
    if not __debug__:
        raise SystemExit('Enable assertions.')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--edges', type=Path, help='fresh formal edge outputs for RTL replay')
    edges = parser.parse_args().edges
    manifest = load(ARCHIVE/'manifest.json')
    check_design(manifest)
    with tempfile.TemporaryDirectory() as directory:
        tmp = Path(directory).resolve()
        if edges:
            subprocess.run([sys.executable, '-IB', BENCH/'images.py', edges.resolve(), tmp/'base'], check=True)
        for name, f in manifest['fixtures'].items():
            review(name, f, tmp, bool(edges))


if __name__ == '__main__':
    main()
