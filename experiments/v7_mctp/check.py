# SPDX-License-Identifier: Apache-2.0
"""Independent field decoder and CRC polynomial division, plus full pin tests."""
import json
from pathlib import Path
import random
from tools.host import CheckedHost, DONE, FAULT
from verification.i2c_block import RegisterTarget
from verification.top_sim import Top
from .mctp import image, request, pec


def decode(packet):
    if len(packet) != 12:
        raise ValueError("length")
    x = int.from_bytes(packet, "big")
    while x.bit_length() > 8:
        x ^= 0x107 << (x.bit_length() - 9)
    if x:
        raise ValueError("PEC")
    dst, cmd, count, src, version, deid, seid, flags, kind, ident, ctrl, _ = packet
    if (dst % 2, cmd, count, src % 2, version, flags >> 3, kind, ident >> 5, ctrl) != (
        0, 15, 8, 1, 1, 25, 0, 4, 2
    ):
        raise ValueError("Get Endpoint ID request header")
    if (not 8 <= dst >> 1 <= 119 or not 8 <= src >> 1 <= 119 or dst >> 1 == src >> 1
            or not 8 <= deid <= 254 or not 8 <= seid <= 254 or deid == seid):
        raise ValueError("outside unicast example")
    return dst >> 1, src >> 1, deid, seid, flags & 7, ident & 31


def params(rng):
    return (*rng.sample(range(8,120),2), *rng.sample(range(8,255),2),
            rng.randrange(8), rng.randrange(32))


def expect_reject(data, reason):
    try:
        decode(data)
    except ValueError as exc:
        assert str(exc) == reason
    else:
        raise AssertionError("invalid request accepted")


def run(lib, khz, args, nack=None, stretch=None, ticks=0, filtered=False, bad=False):
    packet = bytearray(request(*args))
    if bad:
        packet[-1] ^= 1
    img = image(packet, khz)
    peer = RegisterTarget(bytes(256), args[0], nack, stretch, ticks)
    t = Top(lib, peer, half=5, host_type=CheckedHost)
    try:
        h = t.host
        h.load(img, open_drain=3)
        if filtered:
            h.select(0, len(img)-1, 3, 3)
        h.start()
        origin = t.time
        t.advance(80000)
        status = h.status()
        assert len(peer.starts) == 1 and t.state >> 8 == 0
        if ticks is None:
            assert status == FAULT and not peer.stops and len(peer.bytes) < len(packet)
        else:
            target = packet[:nack+1] if nack is not None else packet
            assert peer.bytes == [(v, i != nack) for i, v in enumerate(target)], peer.bytes
            assert len(peer.stops) == 1 and status == (FAULT if nack is not None else DONE)
            rising = [n for n, scl in peer.edges if scl]
            assert min(b-a for a,b in zip(rising,rising[1:])) >= 50000//khz
            if nack is None:
                wire = bytes(v for v,ack in peer.bytes)
                if bad:
                    expect_reject(wire, "PEC")
                else:
                    assert decode(wire) == args
        return dict(khz=khz, args=args, nack=nack, stretch=stretch, ticks=ticks,
                    filtered=filtered, damaged_pec=bad, status=status, words=len(img),
                    observed=peer.bytes, stop_at=peer.stops[0]-origin if peer.stops else None)
    finally:
        t.close()


def main(lib, out):
    seed=0x7c70
    rng=random.Random(seed)
    vector=bytes.fromhex('60 0f 08 41 01 09 08 c8 00 80 02 66')
    assert request()==vector and decode(vector)==(48,32,9,8,0,0)
    for i in range(96):
        damaged=bytearray(vector)
        damaged[i//8]^=1<<(i%8)
        expect_reject(damaged,"PEC")
    controls = [(0,0x61), (1,0x0e), (2,7), (3,0x40), (4,2), (7,0x88),
                (7,0xc0), (8,1), (9,0x40), (9,0xa0), (10,1)]
    for field, val in controls:
        edited=bytearray(vector)
        edited[field]=val
        edited[-1]=pec(edited[:-1])
        expect_reject(edited,"Get Endpoint ID request header")
    checks=[]
    for khz in (100,400):
        for filt in (False,True):
            for tag in range(8):
                for inst in (0,1,30,31):
                    args=(*params(rng)[:4],tag,inst)
                    checks.append(run(lib,khz,args,stretch=rng.randrange(1,109),
                                      ticks=rng.randrange(1,461),filtered=filt))
            for i in range(12):
                checks.append(run(lib,khz,params(rng),nack=i,filtered=filt))
            checks.append(run(lib,khz,params(rng),bad=True,filtered=filt))
            checks.append(run(lib,khz,params(rng),stretch=37,ticks=None,filtered=filt))
    report=dict(seed=seed,vector=vector.hex(),single_bit_rejections=96,valid_pec_header_rejections=len(controls),
                tests=len(checks),cases=checks)
    Path(out).write_text(json.dumps(report,indent=2)+'\n')
    print("Full top", len(checks), "passed. Words",len(image(vector)),
          "host bit-flip controls",96)


if __name__ == '__main__':
    import sys
    main(*sys.argv[1:])
