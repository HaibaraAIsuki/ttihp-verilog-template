# SPDX-License-Identifier: Apache-2.0
"""Independent digital observers. A trace row stores (clock, resolved pins, output enables, output data)."""
def ws_decode(rows, expected, complete):
    assert rows[-1][2] == 0
    assert all(oe in (0, 1) for _, _, oe, _ in rows)
    high = [(t, pins & 1) for (t0, prev, _, _), (t, pins, _, _) in zip(rows, rows[1:]) if (prev ^ pins) & 1]
    assert len(high) == 16 * len(expected), (len(high), expected)
    assert all(v == (i % 2 == 0) for i, (t,v) in enumerate(high))
    active = [t for t,_,oe,_ in rows if oe & 1]
    assert high[0][0] - active[0] > 14000
    release = next(t for t,_,oe,_ in rows if not oe and t > active[0])
    if complete:
        assert release - high[-1][0] > 14000
    word = 0
    for i in range(0, len(high), 2):
        width = high[i+1][0] - high[i][0]
        assert (11 <= width <= 19) or (29 <= width <= 50), width
        word = word * 2 + (width >= 29)
        if i + 2 < len(high):
            low = high[i+2][0] - high[i+1][0]
            assert 29 <= low <= 50, low
            assert width + low == 62 + (i//2)%2
    got = word.to_bytes(len(expected),'big')
    assert got == expected,(got,expected)
    return got.hex()


def mdio_decode(rows, phy, reg, read, value, failure=None):
    assert rows[-1][2] == 0
    assert all(oe in (0,1,3) and not (oe & val & 2) for _,_,oe,val in rows)
    edges=[(t,pin,oe) for (_,old,_,_), (t,pin,oe,_) in zip(rows,rows[1:]) if oe&1 and (pin^old)&1]
    rises=[(t,pin>>1&1,oe) for t,pin,oe in edges if pin&1]
    if failure=='busy':
        assert not rises
        return 'busy'
    assert len(rises)==(48 if failure=='absent' else 65), len(rises)
    assert all(24<=b[0]-a[0]<=27 for a,b in zip(edges,edges[1:])), [b[0]-a[0] for a,b in zip(edges,edges[1:])]
    bits=[v for t,v,oe in rises]
    assert bits[:32]==[1]*32
    def number(a,b):
        return int(''.join(map(str,bits[a:b])),2)
    assert (number(32,34),number(34,36),number(36,41),number(41,46))==(1,2 if read else 1,phy,reg)
    if read:
        assert all(oe==1 for _,_,oe in rises[46:])
        if failure=='absent':
            assert bits[-2:]==[1,1]
            return 'absent'
    assert bits[46:48]==[1,0] and number(48,64)==value
    assert bits[64]==1 and rises[64][2]==1
    return number(48,64)


def cases(rng, num):
    for grb in [0, 0xffffff, 0x00ff00, 0xff0000, 0x0000ff, 0x55aa81] + [rng.randrange(1<<24) for _ in range(num)]:
        yield ('ws',0,0,grb,None)
    for missing in (1,2):
        yield ('ws',0,0,0x12a55a,missing)
    for kind in ('read','write'):
        for phy,reg,value in [(0,0,0),(31,31,65535),(1,2,0xaa55),(17,15,0x8001)] + [
             (rng.randrange(32),rng.randrange(32),rng.randrange(65536)) for _ in range(num)]:
            yield (kind,phy,reg,value,None)
    yield ('read',2,1,0xffff,'absent')
    yield ('read',3,31,0,'busy')
    yield ('write',5,9,0x4361,'busy')
