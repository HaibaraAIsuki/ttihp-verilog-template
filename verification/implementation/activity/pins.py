#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Reconcile SPI samples, data and direction on the exact service replay vectors."""
import argparse
import hashlib
import json
import lzma
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
E = ROOT/'evidence/v10'
ARCHIVE = E/'propagation/service.hex.xz'
RESULT = E/'propagation/service.json'
NORMAL = ('release', 'compatible', 'reprogrammed', 'strong', 'matched', 'expanded')
WAIT = ('strong', 'matched', 'expanded')
PROFILES = ('peak', 'reserve')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def workload(mode, profile, wait, source, stream):
    key = f'{mode}-{profile}'
    if source:
        folder = source[int(wait)]/key
        meta = json.loads((folder/'workload.json').read_bytes())
        raw = (folder/'vectors.hex').read_bytes()
        stream.write(raw)
    else:
        layout = 'release' if mode in ('release', 'strong') else 'selected'
        tag = 'idle/'+key+'-8' if wait else 'activity/'+key
        ref = E/'physical'/layout
        meta = json.loads((ref/(tag+'-typ.json')).read_bytes())['workload']
        for side in ('fast', 'slow'):
            assert meta == json.loads((ref/(tag+'-'+side+'.json')).read_bytes())['workload']
        raw = stream.read(12*meta['samples'])
    assert (meta['mode'], meta['profile'], meta.get('shift_count')) == (mode, profile, 8 if wait else None)
    assert len(raw) == 12*meta['samples'] and sha(raw) == meta['vectors']
    rows = raw.splitlines()
    assert len(rows) == meta['samples'] and all(len(row) == 11 for row in rows)
    assert sha(b''.join(r[0:1]+b' '+r[1:3]+b' '+r[3:5]+b'\n' for r in rows)) == meta['input']
    words = [int(row, 16) for row in rows]
    assert sha(bytes((v >> 32) & 255 for v in words[12:8208])) == meta['boot']
    assert meta['first'] == (19136 if mode == 'strong' else 18309)
    assert meta['bytes'] == 512 and meta['groups'] == 128
    return meta, words


def decode(meta, rows, rom):
    """Decode the master pins first, without reading the program or using its bit offsets."""
    mode, profile = meta['mode'], meta['profile']
    tier = 1 if profile == 'reserve' else 0
    if mode in ('strong', 'matched', 'expanded'):
        schedule = [[5+tier, 4, 16]] * 4
    else:
        schedule = [[5+tier, 4, 66-tier]] * 2 + [[7, 4+tier, 16]] * 2
    assert meta['timing'] == schedule
    lanes = [dict(addresses=set(), enabled=0, rises=set(), releases=set()) for _ in range(4)]
    payload = bytearray()
    cursor = 0
    assert len(rows) == meta['active_cycles'] and all(v >> 40 == 1 and v & 0xff0f0f == 0 for v in rows)
    inputs = [(v >> 32 & 255) | (v >> 24 & 255) << 8 for v in rows]
    assert all(v < 4096 for v in inputs)
    while cursor < len(rows):
        group = len(payload)//32
        stop = cursor
        for i, info in enumerate(lanes):
            # The twelve master bits span two input buses. CS is active low.
            def bus(k):
                return (inputs[k] >> (3*i)) & 7
            end = cursor
            while end < len(rows) and not (bus(end) & 1):
                end += 1
            assert cursor < end and end+32 <= len(rows) and all(bus(k) == 1 for k in range(end, end+32))
            stop = max(stop, end+32)
            assert bus(cursor) == 0
            clk = [k for k in range(cursor+1, end) if bus(k) & 2 and not bus(k-1) & 2]
            assert len(clk) == 32
            low, high, lead = meta['timing'][i]
            assert all(bus(k) == 0 for k in range(cursor, cursor+lead+group%2))
            assert all(bus(k) == 0 for k in range(end-24, end))
            assert clk[0] == cursor+lead+group%2+low and clk[-1]+high+24 == end
            assert all(b-a == low+high for a, b in zip(clk, clk[1:]))
            frame = 0
            for edge in clk:
                bit = bus(edge) >> 2
                frame = 2*frame+bit
                assert all(bus(k) == 4*bit + 2*(k >= edge) for k in range(edge-low, edge+high))
            address = frame >> 8 & 65535
            limit = 128 if i < 2 or mode == 'expanded' else 4
            assert meta['addresses'][i] == limit and address == (31*group+3*i) % limit
            assert frame == (3 << 24 | address << 8)
            info['addresses'].add(address)
            pin = 16 << i
            for j, edge in enumerate(clk[24:]):
                level = (rom[address] >> (7-j)) & 1
                assert rows[edge] & pin and ((rows[edge] >> (12+i)) & 1) == level
                payload.append(level)
            active = [k for k in range(cursor, end+32) if rows[k] & pin]
            assert active and active[-1]-active[0]+1 == len(active)
            assert clk[23] < active[0] and active[-1] < end
            info['enabled'] += len(active)
            info['rises'].add(active[0]-(clk[24]-low))
            info['releases'].add(active[-1]+1-(clk[-1]+high))
        for i in range(4):
            # A shorter stream stays deselected while the longest stream drains.
            a, b, c = meta['timing'][i]
            tail = cursor+c+group%2+32*(a+b)+56
            for k in range(tail, stop):
                assert not (rows[k] & (16 << i))
                assert (inputs[k] >> (3*i) & 7) == 1
        cursor = stop
    assert cursor == len(rows) and len(payload) == 4096 and sha(payload) == meta['payload']
    for i, info in enumerate(lanes):
        assert info['addresses'] == set(range(meta['addresses'][i]))
        info['addresses'] = len(info['addresses'])
        for field in ('rises', 'releases'):
            info[field] = sorted(info[field])
        if mode not in ('release', 'compatible') or i < 2:
            assert info['rises'] == [4]
            extra = mode == 'strong' and i >= 2 and profile == 'reserve'
            assert info['releases'] == [4+extra]
    return dict(cycles=cursor, samples=len(payload), payload=sha(payload), lanes=lanes)


def compare(x, y, control, profile):
    assert x[0] & 255 == y[0] & 255 == 0
    oe = driven = inactive = high = 0
    for k, (a, b) in enumerate(zip(x, y, strict=True)):
        assert a >> 16 == b >> 16  # Inputs, selection and status agree.
        change = a ^ b
        if change & 255:
            oe += 1
            if control == 'strong':
                assert profile == 'reserve' and a & 255 == 0xc0 and b & 255 == 0
                assert x[k-1] & 255 == y[k-1] & 255 == 0xf0 and x[k+1] & 255 == 0
                assert (a ^ x[k-1]) & 0xc000 == 0
                high += ((a >> 8) & 0xc0).bit_count()
        if (change >> 8) & a & b & 255:
            driven += 1
        if change & 0xff00 and not change & 255 and not ((change >> 8) & a & 255):
            inactive += 1
            if control != 'reprogrammed':
                assert (x[k-1] ^ b) & change & 0xff00 == 0
                assert not (((change >> 8) & 255) & ~x[k-1])
                assert not (y[k+1] & change & 0xff00)
    if control == 'strong':
        assert (oe, driven, inactive) == ((0, 0, 120) if profile == 'peak' else (128, 0, 0))
        assert high == (128 if profile == 'reserve' else 0)
    if control == 'compatible':
        assert (oe, driven, inactive) == (0, 0, 188)
    return dict(oe_cycles=oe, common_drive_data_cycles=driven, inactive_only_cycles=inactive,
                extra_high_lane_ticks=high if control == 'strong' else None)


def review(source):
    rom = [int(v, 16) & 255 for v in (ROOT/'programs/v10/rom.hex').read_text().split()]
    results = {}
    path = ARCHIVE.with_suffix('.new') if source else ARCHIVE
    with lzma.open(path, 'wb' if source else 'rb') as stream:
        for profile in PROFILES:
            data, traces, loops = {}, {}, {}
            for mode in NORMAL:
                meta, raw = workload(mode, profile, False, source, stream)
                traces[mode] = raw[meta['first']:]
                data[mode] = decode(meta, traces[mode], rom)
                if mode in WAIT:
                    idle, second = workload(mode, profile, True, source, stream)
                    assert idle['base_trace'] == meta['vectors'] and idle['base_boot'] == meta['boot']
                    assert raw[8208:] == second[8208:] and raw[:8208] != second[:8208]
                    assert all((a ^ b) & 0xffffff == 0 for a, b in zip(raw, second, strict=True))
                    loops[mode] = len(raw)
            comparisons = {}
            for x, y in [('release', 'compatible'), ('release', 'reprogrammed'), ('strong', 'matched')]:
                assert data[x]['payload'] == data[y]['payload']
                comparisons[x+'-'+y] = compare(traces[x], traces[y], x if x == 'strong' else y, profile)
            assert data['matched']['payload'] != data['expanded']['payload']
            results[profile] = dict(service=data, comparisons=comparisons, unchanged_wait_outputs=loops)
            print('PASS', profile, 'six programs, 4096 sampled bits each, three wait controls', comparisons['strong-matched'])
        if not source:
            assert stream.read(1) == b''
    results['archive'] = sha(path.read_bytes())
    if source:
        path.replace(ARCHIVE)
        RESULT.write_text(json.dumps(results, indent=2)+'\n')
    else:
        assert results == json.loads(RESULT.read_bytes())


if __name__ == '__main__':
    if not __debug__:
        sys.exit('Enable assertions.')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--record', nargs=2, type=Path, metavar=('NORMAL', 'WAIT'))
    review(parser.parse_args().record)
