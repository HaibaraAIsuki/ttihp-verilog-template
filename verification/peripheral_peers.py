"""Independent external controllers for PPE-1 peripheral-mode programs."""
import random
from verification.engine_sim import check_terminal
from verification.protocols import wire


class Controller:
    def __init__(self, dut, pins=255, *, oe_mask=4, i2c=False):
        self.d = dut
        self.pins = pins
        self.oe_mask = oe_mask
        self.i2c = i2c
        self.edges = []
        self.set(pins)

    def set(self, levels):
        self.pins = levels
        self.d.pins(levels)

    def step(self, ticks):
        end = self.d.time + ticks
        old = self.d.state & 0xffff
        while self.d.time < end:
            state = self.d.step(end-self.d.time,watch=True)
            drive = state & 0xffff
            oe, out = drive >> 8, drive & 255
            assert not oe & ~self.oe_mask, (oe,self.oe_mask)
            if self.i2c:
                assert not oe & out, "actively drove high on SDA"
                if self.pins & 1:
                    assert ((drive^old) & 0x200) == 0, "target changed SDA during SCL high"
            if drive != old:
                self.edges.append((self.d.time,drive))
            old = drive

    def resolved(self):
        return wire(self.d.state,self.pins)


def spi_external(d, mode, request, response, *, half=25, jitter=0, seed=0, cut=None,
                 time_start=8, stuck=False, preserve=False):
    """Sample MISO on the controller's actual edges, with irregular half-cycles.

    cut is a half-edge ordinal 0..14 for early release mid-frame. When stuck,
    freeze active CS and SCK, then ABORT. Return earliest setup and CS-off delay.
    """
    rng = random.Random(seed)
    idle, cpha = mode >> 1, mode & 1
    def levels(sck=idle, mosi=1, cs=0):
        return 0xf4 | (cs << 3) | (mosi << 1) | sck
    def width():
        return half+rng.randint(-jitter,jitter)
    c=Controller(d,levels(cs=1))
    c.step(4)
    d.start(response)
    c.step(time_start)
    assert not d.state & 0xff00, "MISO driven before chip select"
    c.set(levels(mosi=request>>7))
    c.step(width())
    observed, setups = [], []
    ordinal = 0
    for bit in range(7,-1,-1):
        mosi = request >> bit & 1
        for leading in (True,False):
            sample = leading != bool(cpha)
            if sample:
                assert d.state & 0x400, "MISO missing at controller sampling edge"
                samplesetup = d.time - c.edges[-1][0]
                setups.append(samplesetup)
                observed.append(c.resolved() >> 2 & 1)
            sck = 1-idle if leading else idle
            launch_mosi = mosi if (leading or cpha or bit == 0) else (request >> (bit-1)) & 1
            c.set(levels(sck, launch_mosi))
            duration = width()
            if ordinal == cut:
                c.step(max(1,duration//2))
                if stuck:
                    c.step(2048)
                    assert d.state >> 24 == 1, "clock stall with selected target must be host-abortable"
                    d.cmd(6)
                    check_terminal(d.state,fault=True)
                    return 0,0
                start = d.time
                c.set(levels(sck,launch_mosi,cs=1))
                c.step(12)
                check_terminal(d.state,fault=True)
                release=next((t for t,drive in c.edges if t>=start and not drive&0x400),start)
                return 0,release-start
            c.step(duration)
            ordinal += 1
    c.set(levels(cs=1))
    c.step(10)
    assert observed == [response>>i & 1 for i in range(7,-1,-1)], (mode,observed,response)
    check_terminal(d.state,request)
    return min(setups),0


class I2CController(Controller):
    def __init__(self,dut,khz,seed=0,jitter=0):
        super().__init__(dut,255,oe_mask=2,i2c=True)
        self.low, self.high = ((245,255) if khz == 100 else (77,48))
        self.jitter=jitter
        self.rng=random.Random(seed)
        self.step(10)

    def vary(self, n):
        return n+self.rng.randint(0,self.jitter)

    def bus(self,scl,sda):
        self.set(0xfc|(sda<<1)|scl)

    def start(self):
        self.bus(1,1)
        self.step(self.vary(self.high))
        self.bus(1,0)
        self.step(self.vary(self.high))
        self.bus(0,0)

    def slot(self, value):
        # Give a 4-clock digital data hold after SCL falls before changing SDA.
        self.step(4)
        self.bus(0,value)
        self.step(self.vary(self.low)-4)
        sampled=(self.resolved()>>1)&1
        self.bus(1,value)
        self.step(self.vary(self.high))
        assert ((self.resolved()>>1)&1) == sampled, "SDA not stable during high"
        self.bus(0,value)
        return sampled

    def send(self, byte, expected_ack):
        for n in range(7,-1,-1):
            bit = (byte >> n) & 1
            assert self.slot(bit) == bit, "unexpected target drive in controller data slot"
        assert (self.slot(1)==0) == expected_ack, (hex(byte),expected_ack)

    def receive(self, ack=False):
        bits=[self.slot(1) for _ in range(8)]
        self.slot(int(not ack))
        return sum(bit<<(7-i) for i,bit in enumerate(bits))

    def stop(self):
        self.step(4)
        self.bus(0,0)
        self.step(self.vary(self.low)-4)
        self.bus(1,0)
        self.step(self.vary(self.high))
        self.bus(1,1)
        self.step(self.vary(self.high))


def i2c_external(d, address, read, data, *, khz=400, seed=0, jitter=0,
                 wrong_first=None, nack_read=False, no_stop=False):
    p=I2CController(d,khz,seed,jitter)
    d.start(data)
    if wrong_first is not None:
        p.start()
        p.send(wrong_first,False)
        p.send(data,False)
        p.stop()
        assert d.state >> 24 == 1, "should still listen after unrelated exchange"
    p.start()
    p.send(address << 1 | int(read),True)
    if read:
        assert p.receive(ack=nack_read) == data
    else:
        p.send(data,True)
    if no_stop:
        # Another data clock in place of the required STOP for the one-byte image.
        p.slot(0)
        p.slot(0)
    else:
        p.stop()
    p.step(8)
    check_terminal(d.state,0 if read else data,fault=(nack_read or no_stop))
