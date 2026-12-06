# SPDX-License-Identifier: Apache-2.0
"""Public-pin RTL / gate-level regression with independent host framing."""
import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, FallingEdge, Timer


class Host:
    def __init__(self, dut):
        self.dut = dut
        self.select_status = True

    async def wait(self, cycles):
        await ClockCycles(self.dut.clk, cycles)
        await FallingEdge(self.dut.clk)

    async def level(self, cs, sck=0, data=0, dwell=4):
        self.dut.ui_in.value = self.select_status << 3 | data << 2 | sck << 1 | cs
        await self.wait(dwell)

    async def bits(self, bits):
        await self.level(1)
        await self.level(0)
        for bit in bits:
            await self.level(0, 0, bit)
            await self.level(0, 1, bit)
        await self.level(0)
        await self.level(1, dwell=6)

    async def send(self, command, argument=0):
        frame = command << 16 | argument
        await self.bits(map(int, f"{frame:024b}"))

    async def load(self, words, od_mask=0):
        await self.send(1)
        for word in words:
            await self.send(2, word)
        await self.send(3, od_mask)
        await self.send(5, len(words))

    def check_status(self, status):
        assert int(self.dut.uo_out.value) == status

    async def read_result(self):
        self.select_status = False
        await self.level(1)
        value = int(self.dut.uo_out.value)
        self.select_status = True
        await self.level(1)
        return value


async def reset(dut):
    dut.rst_n.value = 0
    dut.ena.value = 1
    dut.ui_in.value = 9
    dut.uio_in.value = 0
    cocotb.start_soon(Clock(dut.clk, 20, unit="ns").start())
    host = Host(dut)
    await host.wait(5)
    dut.rst_n.value = 1
    await host.wait(6)
    host.check_status(0xa0)
    assert int(dut.uio_oe.value) == 0
    return host


@cocotb.test()
async def download_execute_reload_and_mask(dut):
    host = await reset(dut)
    # Drive four highs, sample lane 0 eight times MSB first, and release.
    # Lanes 0 and 2 are open-drain so only push-pull lanes can drive high.
    dut.uio_in.value = 1
    await host.load([0x2fff, 0x101f, 0x6008, 0x4004, 0x7003, 0], od_mask=5)
    host.check_status(0xa1)
    assert int(dut.uio_oe.value) == 10 and int(dut.uio_out.value) == 10
    await host.wait(55)
    host.check_status(0xa2)
    assert int(dut.uio_oe.value) == 0
    assert await host.read_result() == 255
    dut.uio_in.value = 2
    await host.load([0x4001, 0])
    await host.wait(8)
    host.check_status(0xa2)
    assert await host.read_result() == 128


@cocotb.test()
async def incomplete_frame_reset_and_abort(dut):
    host = await reset(dut)
    for size in (0, 1, 23, 25, 32):
        await host.bits([0] * size)
        host.check_status(0xa4)
        await host.send(1)
        host.check_status(0xa0)
    # Nonzero reserved header cannot alias CLEAR.
    await host.bits(map(int, f"{0xf10000:024b}"))
    host.check_status(0xa4)
    await host.send(1)
    await host.send(5, 0)
    host.check_status(0xa4)
    # Deselect while driving. The enable mask must take effect even
    # before a clock edge. Hold deselection across clocks to erase state.
    await host.load([0x2111, 0x9001])
    assert int(dut.uio_oe.value) == 1
    dut.ena.value = 0
    await Timer(4, unit="ns")
    assert int(dut.uio_oe.value) == 0
    await host.wait(3)
    dut.ena.value = 1
    await host.level(1, dwell=8)
    await host.send(5, 2)
    host.check_status(0xa4)
    await host.load([0x2111, 0x9001])
    await host.send(6)
    host.check_status(0xa4)
    assert int(dut.uio_oe.value) == 0
    # Reset during a short frame; trailing bits cannot become a command.
    await host.level(0)
    await host.level(0, 1)
    dut.rst_n.value = 0
    await host.wait(3)
    dut.rst_n.value = 1
    await host.level(0)
    await host.level(0, 1)
    await host.level(1, dwell=8)
    host.check_status(0xa0)


# Independent pin peers below only see package signals. The same assertions run
# against the hardened chip's functional gate netlist in the official GL job.
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.programs import uart_rx, spi, i2c_read, jtag_scan


async def stage(host, image, data=0, od=0):
    await host.send(1)
    for word in image:
        await host.send(2, word)
    await host.send(3, od)
    await host.send(4, data)
    return len(image)


async def bus_transaction(host, nwords, peer, maximum=12000):
    """The peer changes pins on the falling system edge. It uses observed bus edges."""
    d = host.dut

    async def monitor():
        started = False
        for t in range(maximum):
            await FallingEdge(d.clk)
            oe, out = int(d.uio_oe.value), int(d.uio_out.value)
            assert not oe & 0xf0
            d.uio_in.value = peer(t, oe, out)
            status = int(d.uo_out.value)
            if status == 0xa1:
                started = True
            if started and status in (0xa2, 0xa4):
                assert not oe
                return status
        raise AssertionError("peer timed out waiting for terminal status")

    job = cocotb.start_soon(monitor())
    await host.send(5, nwords)
    return await job


@cocotb.test()
async def public_pins_uart_receive(dut):
    host = await reset(dut)
    dut.uio_in.value = 255
    n = await stage(host, uart_rx())
    await host.send(5, n)
    # A UART independent of the FPGA clock starts at a non-integer cycle.
    await Timer(37, unit="ns")
    expected = 0xd2
    for level in [0] + [(expected >> i) & 1 for i in range(8)] + [1]:
        dut.uio_in.value = 255 if level else 253
        await Timer(8830, unit="ns")  # +1.7% sender bit period
    host.check_status(0xa2)
    assert await host.read_result() == expected


@cocotb.test()
async def public_pins_spi_transfer(dut):
    host = await reset(dut)
    # SPI mode 3. The peripheral launches MISO on the leading edge and
    # captures MOSI on the trailing edge while selected.
    n = await stage(host, spi(3), data=0x93)
    prev = 1
    reply, sent, miso, edges = 0xb2, [], 1, []

    def peer(t, oe, out):
        nonlocal prev, miso
        pins = (out & oe) | (~oe & 255)
        cs, clk = (pins >> 3) & 1, pins & 1
        if not cs and clk != prev:
            edges.append(t)
            if clk:
                sent.append((pins >> 1) & 1)
            else:
                miso = (reply >> (7-len(sent))) & 1
        prev = clk
        return (pins & ~4) | miso << 2

    assert await bus_transaction(host, n, peer) == 0xa2
    assert len(edges) == 16 and all(b-a == 25 for a,b in zip(edges, edges[1:]))
    assert sent == [int(x) for x in f"{0x93:08b}"] and await host.read_result() == reply


@cocotb.test()
async def public_pins_i2c_register_read(dut):
    host = await reset(dut)
    dut.uio_in.value = 255
    n = await stage(host, i2c_read(), data=0x39, od=3)
    old_scl = old_sda = 1
    active, reading, pull_sda = False, False, False
    bit, shift, starts, stops = 0, 0, 0, 0
    received, acknowledgements = [], []
    read_value = 0x96

    def peer(t, oe, out):
        nonlocal old_scl, old_sda, active, reading, pull_sda, bit, shift, starts, stops
        assert not (oe & out & 3), "PPE drove an I2C line high"
        scl = int(not (oe & 1))
        if active and old_scl and not scl:
            if bit == 9:
                if len(received) == 3:
                    reading = True
                bit, shift = 0, 0
            pull_sda = ((not reading and bit == 8) or
                        (reading and bit < 8 and not ((read_value >> (7-bit)) & 1)))
        sda = int(not (oe & 2 or pull_sda))
        if old_scl and scl and (sda != old_sda):
            if sda == 0:
                active, reading, pull_sda = True, False, False
                bit, shift = 0, 0
                starts += 1
            else:
                active, pull_sda = False, False
                stops += 1
        if active and not old_scl and scl:
            if bit < 8:
                shift = (shift << 1) | sda
                if bit == 7:
                    received.append(shift)
            else:
                acknowledgements.append(sda)
            bit += 1
        old_scl, old_sda = scl, sda
        return 252 | scl | sda << 1

    assert await bus_transaction(host, n, peer) == 0xa2
    assert (starts, stops) == (2, 1)
    assert received == [0xa4, 0x39, 0xa5, read_value]
    assert acknowledgements == [0, 0, 0, 1]
    assert await host.read_result() == read_value


@cocotb.test()
async def public_pins_jtag_tap(dut):
    host = await reset(dut)
    n = await stage(host, jtag_scan(), data=0xa6)
    # TAP state table indexed by TMS. Start in Pause-IR to exercise recovery.
    next_state = [(1,0), (1,2), (3,9), (4,5), (4,5), (6,8), (6,7), (4,8),
                  (1,2), (10,0), (11,12), (11,12), (13,15), (13,14), (11,15), (1,2)]
    state, prev, shift, tdo, reset_seen = 13, 0, 0, 0, False
    scans = []

    def peer(t, oe, out):
        nonlocal state, prev, shift, tdo, reset_seen
        tck = out & oe & 1
        if tck and not prev:
            bit, tms = (out >> 2) & 1, (out >> 1) & 1
            if state == 3: shift = 0x69
            if state == 10: shift = 1
            if state == 4: shift = (shift >> 1) | (bit << 7)
            if state == 11: shift = (shift >> 1) | (bit << 3)
            if state in (8,15) and reset_seen: scans.append((state, shift))
            state = next_state[state][tms]
            if state == 0: reset_seen = True
        if prev and not tck and state in (4,11):
            tdo = shift & 1
        prev = tck
        return ((out & oe) | (~oe & 0xf7)) & ~8 | tdo << 3

    assert await bus_transaction(host, n, peer) == 0xa2
    assert scans == [(15,2), (8,0xa6)] and state == 1
    assert await host.read_result() == 0x69


async def read_page(host, number):
    host.dut.ui_in.value = (number << 3) | 1
    await host.wait(4)
    val = int(host.dut.uo_out.value)
    await host.level(1)
    return val


@cocotb.test()
async def resident_upper_word_and_crc(dut):
    """Select and run address 255. A correctly framed wrong payload must be caught."""
    import binascii
    host = await reset(dut)
    # Using different payloads exercises both RAM address and CRC. Any
    # incorrect entry into the padding faults or emits a different trace.
    words = [0xe000 | (i+2) for i in range(253)] + [0x2111,0x102f,0]
    crc = binascii.crc_hqx(b"".join(w.to_bytes(2,"big") for w in words),0xffff)
    await host.send(1)
    for w in words: await host.send(2,w)
    await host.send(13,crc)
    assert await read_page(host,2) == 0x82
    # A request that arrives after a short program completes is harmless.
    await host.send(10,0xffff)
    await host.send(5,256)
    host.check_status(DONE_STATUS)
    await host.send(12)
    host.check_status(DONE_STATUS)
    await host.send(10,0xfffd)
    await host.send(3,0)
    await host.send(5,256)
    assert int(dut.uio_oe.value)==1
    await host.wait(65)
    host.check_status(DONE_STATUS)
    assert int(dut.uio_oe.value)==0
    # The good image remains usable after an attempted append to a sealed image.
    await host.send(2,0)
    host.check_status(0xa4)
    await host.send(11)
    host.check_status(0xa0)
    assert await read_page(host,2)==0x82
    # A CRC mismatch invalidates the frontier even across PARK.
    await host.send(13,crc ^ 1)
    host.check_status(0xa4)
    await host.send(11)
    assert await read_page(host,2)==2
    await host.send(5,256)
    host.check_status(0xa4)


DONE_STATUS=0xa2


@cocotb.test()
async def boundaries_queues_and_filtered_glitches(dut):
    host=await reset(dut)
    # Wait for high. Suppress a two-clock pulse on lane 0 when filtering is enabled.
    for cfg,width,succeeds in ((0,2,True),(16,2,False),(16,5,True)):
        dut.uio_in.value=0
        n=await stage(host,[0x321f,0],od=cfg)
        await host.send(5,n)
        dut.uio_in.value=1
        await host.wait(width)
        dut.uio_in.value=0
        await host.wait(40)
        host.check_status(DONE_STATUS if succeeds else 0xa4)
    # A CHECKPOINT can only stop where the author placed it. A blocked program
    # may have none, in which case PARK is the documented time-bounded escape.
    n=await stage(host,[0x2111,0x1190,0xe001,0x9000],od=0)
    await host.send(5,n)
    await host.send(12)
    assert int(dut.uio_oe.value)==1 and await read_page(host,2)&64
    await host.wait(420)
    host.check_status(DONE_STATUS)
    assert int(dut.uio_oe.value)==0
    n=await stage(host,[0xf7ff,0xf800,0xe000],od=0)
    await host.send(5,n)
    await host.send(12)
    host.check_status(0xa1)
    await host.send(8,0xac)
    await host.wait(6)
    host.check_status(0xa4)
    assert await read_page(host,2)&1
    # RXPUT sent the initial (zero) RX register, then FAIL. Drain good data
    # while faulted; the transmit room flag stays low until PARK.
    assert await read_page(host,3)==0
    await host.send(9)
    assert await read_page(host,2)==0
    await host.send(11)
    host.check_status(0xa0)
    assert await read_page(host,2)==2


@cocotb.test()
async def sampled_gpio_handoff(dut):
    """Guard the digital boundary even for firmware that omits an explicit idle preload."""
    host=await reset(dut)
    # On END, only previously driven bits may persist on the disconnected
    # data wires for the first high-Z cycle. Check the clock on both sides.
    for endpoint in (0x0000, 0xe000):  # natural END and an immediate fault
        n=await stage(host,[0x2f5f,0x101f,endpoint])
        await host.send(5,n)
        assert int(dut.uio_oe.value)==15
        previous=0
        for _ in range(45):
            await FallingEdge(dut.clk)
            en,raw=int(dut.uio_oe.value),int(dut.uio_out.value)
            if en==0:
                assert previous==5 and raw==previous
                break
            assert (en,raw)==(15,5)
            previous=raw
        else: raise AssertionError("no pin release observed")
        await FallingEdge(dut.clk)
        assert (int(dut.uio_oe.value),int(dut.uio_out.value))==(0,0)
        host.check_status(0xa2 if endpoint==0 else 0xa4)


@cocotb.test()
async def i2c_stop_requires_actual_high(dut):
    """A peer may keep SDA low at STOP even after ACKing both transmitted bytes."""
    from tools.programs import i2c_write
    host=await reset(dut)
    for hold,expected in ((260,0xa2), (10000,0xa4)):
        dut.uio_in.value=255
        words=await stage(host,i2c_write(address=0x39,khz=400),data=0x52,od=3)
        prior_c=prior_d=1
        active=False
        bits=complete=0
        clamp_at=stop_at=completed_at=None
        ack=False

        def peer(t,oe,raw):
            nonlocal active,prior_c,prior_d,bits,complete,clamp_at,stop_at,completed_at,ack
            assert (oe & ~3)==0 and not (oe&raw&3)
            c=int(not oe&1)
            if active and prior_c and not c:
                if bits==9:
                    complete+=1;bits=0
                    if complete==2: clamp_at=t
                ack=complete<2 and bits==8
            clamp=clamp_at is not None and t-clamp_at<hold
            s=int(not(oe&2 or ack or clamp))
            if c and prior_c and s!=prior_d:
                if not s: active=True
                elif active: stop_at=t;active=False
            if active and c and not prior_c: bits+=1
            if int(dut.uo_out.value)==expected and clamp_at is not None: completed_at=t
            prior_c,prior_d=c,s
            return 252|c|(s<<1)

        assert await bus_transaction(host,words,peer,maximum=15000)==expected
        assert complete==2 and clamp_at is not None and completed_at is not None
        if expected==0xa2:
            assert stop_at is not None and stop_at>=clamp_at+hold
            assert completed_at-stop_at>=65
        else: assert stop_at is None


@cocotb.test()
async def forward_received_byte_on_the_wire(dut):
    """The host starts each transaction with a deliberately wrong staged byte."""
    from tools.resident import link
    image, _ = link([("echo", (Path(__file__).resolve().parents[1] /
                               "programs/uart_echo.ppe").read_text())])
    assert len(image) == 22 and image.count(0xa101) == 1
    h = await reset(dut)
    samples_per_bit = 434
    for byte, valid_stop in ((0x00, True), (0xff, True), (0xa6, True),
                             (0x59, True), (0xff, False)):
        dut.uio_in.value = 255
        n = await stage(h, image, data=byte ^ 255)
        t0 = tx_start = None
        high = 1
        decoded = []
        frame = [0] + [(byte >> i) & 1 for i in range(8)] + [int(valid_stop)]

        def peer(t, oe, raw):
            nonlocal t0, tx_start, high
            assert not oe & 0xfe
            if t0 is None and int(dut.uo_out.value) == 0xa1:
                t0 = t + 19
            rx = 1
            if t0 is not None and 0 <= t-t0 < len(frame)*samples_per_bit:
                rx = frame[(t-t0)//samples_per_bit]
            tx = raw & 1 if oe & 1 else 1
            if high and not tx and tx_start is None:
                tx_start = t
            if tx_start is not None:
                delta = t - tx_start
                if delta % samples_per_bit == samples_per_bit//2 and len(decoded) < 10:
                    decoded.append(tx)
            high = tx
            return 0xfc | (rx << 1) | tx

        assert await bus_transaction(h, n, peer, maximum=12000) == (0xa2 if valid_stop else 0xa4)
        if valid_stop:
            assert decoded == frame and await h.read_result() == byte
        else:
            assert tx_start is None and not decoded


@cocotb.test()
async def deselect_between_clock_edges_invalidates_the_image(dut):
    """A pulse wholly between two active edges must quarantine the old image."""
    h = await reset(dut)
    for control in (dut.ena, dut.rst_n):
        await h.load([0x2111, 0x9001])
        assert int(dut.uio_oe.value) == 1
        await FallingEdge(dut.clk)
        await Timer(1, unit="ns")
        control.value = 0
        await Timer(4, unit="ns")
        assert not int(dut.uio_oe.value)
        control.value = 1
        await Timer(3, unit="ns")
        assert not int(dut.uio_oe.value)
        await h.level(1, dwell=10)
        h.check_status(0xa0)
        await h.send(5, 2)
        h.check_status(0xa4)
        assert not int(dut.uio_oe.value)


async def follow_pins(dut, device, switch):
    """Expose only the functional project pins to an independent wire partner."""
    class Port:
        time = 0

        @property
        def state(self):
            return int(dut.uio_out.value) | int(dut.uio_oe.value) << 8

        def pins(self, value):
            dut.uio_in.value = value
    p = Port()
    while switch[0]:
        await FallingEdge(dut.clk)
        p.time += 1
        device.inspect(p)


@cocotb.test()
async def i2c_block_stalls_then_finishes(dut):
    from tools.i2c_block import image
    from verification.i2c_block import RegisterTarget
    h = await reset(dut)
    words = image(6)
    n = await stage(h, words, data=0xfe, od=3)
    # A six-byte wrapping read. No FIFO service until the third byte blocks.
    memory = bytes((i ^ 0xa5) for i in range(256))
    device = RegisterTarget(memory, 0x52, stretch=11, ticks=165)
    on = [True]
    job = cocotb.start_soon(follow_pins(dut, device, on))
    await h.send(5, n)
    await h.wait(10000)
    h.check_status(0xa1)
    assert (await read_page(h, 2) >> 2) & 3 == 2
    assert int(dut.uio_oe.value) & 1 and not device.last & 1
    clocks = len(device.edges)
    await h.wait(800)
    assert len(device.edges) == clocks
    got = []
    for _ in range(96):
        if await read_page(h, 2) & 1:
            got.append(await read_page(h, 3))
            await h.send(9)
        else:
            await h.wait(125)
            if int(dut.uo_out.value) == DONE_STATUS:
                if not await read_page(h, 2) & 1:
                    break
    h.check_status(DONE_STATUS)
    on[0] = False
    await job
    expected = [memory[(0xfe+i)&255] for i in range(6)]
    assert got == expected
    assert device.bytes == [(0xa4, True), (0xfe, True), (0xa5, True)] + [
        (v, i < 5) for i, v in enumerate(expected)]
    assert len(device.stops) == 1 and len(device.starts) == 2
    assert int(dut.uio_oe.value) == 0


@cocotb.test()
async def jtag_mixed_chain_marker_and_id(dut):
    import random
    from tools.jtag_chain import image, parse
    from verification.jtag_chain import Chain
    h = await reset(dut)
    words, segments = image(40)
    await stage(h, words)
    code = 0x13631093
    device = Chain([None, code, None], random.Random(30175), lag=17, bias=7)
    on = [True]
    job = cocotb.start_soon(follow_pins(dut, device, on))
    readings = []
    for name in ('measure', 'read'):
        bounds = segments[name]
        await h.send(10, bounds['last'] << 8 | bounds['first'])
        await h.send(3, 0)
        await h.send(5, len(words))
        got = bytearray()
        for _ in range(100):
            if await read_page(h, 2) & 1:
                got.append(await read_page(h, 3))
                await h.send(9)
            else:
                await h.wait(128)
                if int(dut.uo_out.value) == DONE_STATUS and not await read_page(h, 2) & 1:
                    break
        h.check_status(DONE_STATUS)
        assert len(got) == 5
        readings.append(got)
    on[0] = False
    await job
    assert int.from_bytes(readings[0], 'little') == (1 << 33)
    assert parse(*readings) == [None, code, None]
    assert device.end_states == [('idle', 'idle', 'idle')]*2 and int(dut.uio_oe.value) == 0

    assert len(device.clock_releases) == 2
    assert all(event[1] >= event[2] for event in device.clock_releases)


@cocotb.test()
async def v7_stream_loopback(dut):
    """Return the digital line at each falling edge and check the entire FCS."""
    import zlib
    h = await reset(dut)
    words = [0x2111, 0xd606, 0xd001, 0xd606, 0x101f, 0, 0xe000]
    await h.send(1)
    for word in words:
        await h.send(2, word)
    await h.send(3)
    await h.send(14, 0xd608)
    assert int(dut.uio_oe.value) == 0
    await h.send(5, len(words))
    await h.wait(5)
    body = bytes(range(60))
    frame = b'\x55' * 7 + b'\xd5' + body
    expected = frame + zlib.crc32(body).to_bytes(4, 'little')
    sent, received, complete = 0, bytearray(), False
    for _ in range(3400):
        oe = int(dut.uio_oe.value)
        if not oe:
            break
        assert oe == 0xdc
        pins = int(dut.uio_out.value)
        assert not pins & 128
        complete |= bool(pins & 64)
        if pins & 8:
            received.append(int(dut.uo_out.value))
        control = (pins & 16) << 1
        dut.ui_in.value = 9
        if pins & 4 and sent < len(frame):
            dut.ui_in.value = frame[sent]
            sent += 1
            control |= 3 if sent == len(frame) else 1
        dut.uio_in.value = control
        await FallingEdge(dut.clk)
    assert complete and sent == len(frame) and received == expected
    assert not int(dut.uio_oe.value)
    await h.wait(6)
    h.check_status(0xa2)
