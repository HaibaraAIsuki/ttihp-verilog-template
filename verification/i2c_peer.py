"""Pin-level open-drain target, bus monitor and timing scoreboard.

The target decodes STARTs, bit and ACK slots, repeated START and STOP solely
from resolved SCL/SDA. Stretching holds SCL across a requested release.
"""
from dataclasses import dataclass, field
from verification.engine_sim import check_terminal


@dataclass
class Bus:
    address: int
    reply: int
    nack: int = -1
    target_sda: int = 1
    scl: int = 1
    sda: int = 1
    active: bool = False
    reading: bool = False
    address_slot: bool = True
    width: int = 0
    shift: int = 0
    starts: list = field(default_factory=list)
    stops: list = field(default_factory=list)
    bytes: list = field(default_factory=list)  # (wire byte, acked, master drove byte)
    pulses: list = field(default_factory=list)
    setup_data: list = field(default_factory=list)
    setup_sr: list = field(default_factory=list)
    hold_start: list = field(default_factory=list)
    setup_stop: list = field(default_factory=list)
    last_rise: int = -1
    last_fall: int = -1
    last_change: int = 0
    just_started: bool = False

    def observe(self, now, scl, sda):
        if self.scl == scl == 1 and sda != self.sda:
            if sda == 0:
                if self.active:
                    self.setup_sr.append(now-self.last_rise)
                self.starts.append(now)
                self.active = self.just_started = True
                self.reading = False
                self.address_slot = True
                self.width = self.shift = 0
                self.target_sda = 1
            else:
                if self.active:
                    self.setup_stop.append(now-self.last_rise)
                    self.stops.append(now)
                self.active = False
                self.target_sda = 1
        if self.active and self.scl != scl:
            if scl:
                if self.last_fall >= 0:
                    self.pulses.append(('low', now-self.last_fall))
                self.last_rise = now
                self.setup_data.append(now-self.last_change)
                self.width += 1
                if self.width <= 8:
                    self.shift = (self.shift << 1) | sda
                elif self.width == 9:
                    self.bytes.append((self.shift, not bool(sda), not self.reading))
                    if self.reading:
                        assert sda == 1, "reader must NACK the final byte"
                else:
                    raise AssertionError("unexpected extra SCL pulse")
            else:
                if self.just_started:
                    self.hold_start.append(now-self.starts[-1])
                    self.just_started = False
                elif self.last_rise >= 0:
                    self.pulses.append(('high', now-self.last_rise))
                self.last_fall = now
                if self.width == 8:
                    # Release after target's final data bit. A receiver ACKs only
                    # an addressed exchange and only when the injected NACK permits.
                    acknowledge = (not self.reading and len(self.bytes) != self.nack and
                                   (not self.address_slot or self.shift >> 1 == self.address))
                    self.target_sda = int(not acknowledge)
                elif self.width == 9:
                    if self.address_slot:
                        self.reading = bool(self.shift & 1) and self.bytes[-1][1]
                        self.address_slot = False
                    elif self.reading and not self.bytes[-1][1]:
                        self.reading = False  # final NACK releases SDA for STOP
                    self.width = self.shift = 0
                    self.target_sda = (self.reply >> 7) & 1 if self.reading else 1
                elif self.reading:
                    self.target_sda = self.reply >> (7-self.width) & 1
        if self.sda != sda:
            self.last_change = now
        self.scl, self.sda = scl, sda

    def timing(self, khz):
        low = [n for level,n in self.pulses if level == 'low']
        high = [n for level,n in self.pulses if level == 'high']
        # Ceil each NXP UM10204 Table 11 time to a 20 ns engine period.
        limits = (235,200,13,235,200,200) if khz == 100 else (65,30,5,30,30,30)
        actual = (min(low), min(high), min(self.setup_data), min(self.setup_sr, default=2**30),
                  min(self.hold_start), min(self.setup_stop))
        for name,value,limit in zip(('tLOW','tHIGH','tSU;DAT','tSU;STA','tHD;STA','tSU;STO'),actual,limits):
            assert value >= limit, (name,value,limit)
        # Check frequency on adjacent low-high pairs within the same clock pulse.
        periods = [q[1]+r[1] for q,r in zip(self.pulses,self.pulses[1:])
                   if q[0] == 'low' and r[0] == 'high']
        assert min(periods) >= 50_000//khz, (min(periods), khz)
        return (*actual, min(periods))


def i2c_transfer(d, *, register=0x39, reply=0x9c, address=0x52, read=False, khz=400,
                 nack=-1, stretch_at=-1, stretch=0, stuck=0, graceful=False,
                 stretch_limit=509):
    """Return time and byte observations, after asserting expected wire behavior.

    stuck bits 0,1 force SCL,SDA low from before START. stretch_at identifies
    the numbered SCL low interval, starting with 1, as seen by the target.
    """
    b = Bus(address, reply, nack)
    d.pins(255 & ~stuck)
    d.step(4)
    d.start(register)
    first = d.time
    old_low = False
    cell = 0
    stretching = False
    release = None
    while d.state >> 24 == 1:
        assert d.time-first < 50000, (d.time-first, b.bytes)
        state = d.state
        oe, out = state >> 8 & 255, state & 255
        assert not (oe & out), f"master actively drove an open-drain line high at {d.time}"
        assert not (oe & ~3), "master drove an unrelated GPIO"
        low = bool(oe & 1)
        if low and not old_low:
            cell += 1
            if cell == stretch_at:
                stretching = True
        elif old_low and not low and stretching:
            release = d.time+stretch
        old_low = low
        if release is not None and d.time >= release:
            stretching, release = False, None
        peer = (0xfc | ((b.target_sda << 1) | int(not stretching))) & ~stuck
        resolved = ((out | ~oe) & peer) & 3
        b.observe(d.time, resolved & 1, resolved >> 1)
        # Respond to a clock edge now. At most one follow-up SDA edge occurs.
        peer = (0xfc | (b.target_sda << 1) | int(not stretching)) & ~stuck
        settled = ((out | ~oe) & peer) & 3
        if settled != resolved:
            b.observe(d.time, settled & 1, settled >> 1)
        d.pins(peer)
        n = min(1024, release-d.time) if release is not None else 1024
        d.step(n, watch=True)
    check_terminal(d.state, reply if read else 0, fault=(nack >= 0 or bool(stuck) or stretch > stretch_limit))
    if stuck:
        # A stuck bus must produce no valid transaction. On SDA stuck low the
        # target may interpret pre-existing low during startup as a START.
        assert not b.bytes
        return b
    if stretch > stretch_limit:  # includes the two input synchronization edges
        assert not b.stops
        return b
    expected = [(address << 1,True,True),(register,True,True)]
    if read:
        expected.extend([((address<<1)|1,True,True),(reply,False,False)])
    if nack >= 0:
        expected = expected[:nack+1]
        expected[-1] = (expected[-1][0],False,True)
    assert b.bytes == expected, (b.bytes, expected)
    assert len(b.starts) == (2 if read and (nack < 0 or nack >= 2) else 1)
    if nack == -1 or graceful:
        assert len(b.stops) == 1, b.stops
        assert d.time-b.stops[0] >= (235 if khz == 100 else 65), "bus-free time"
        b.timing(khz)
    else:
        assert not b.stops, "v1 immediate NACK path behavior changed"
    return b
