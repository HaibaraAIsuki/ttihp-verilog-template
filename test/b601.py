"""Check four-engine profile selection through public pins on RTL and gate netlists."""
from binascii import crc_hqx
from pathlib import Path

import cocotb
from cocotb.triggers import Timer


def boot(binary=None):
    # The fixture stores only the linked bytes of the little-endian image.
    if binary is None:
        binary = bytes.fromhex(Path("b601.code").read_text())
    assert 0 < len(binary) <= 3584
    binary = binary.ljust(4096, b"\xa5")
    data = b"".join(binary[i:i+4][::-1] for i in range(0, 4096, 4))
    yield from (0x80 | int(n, 16) for n in data.hex())
    yield from (0x90 | int(n, 16) for n in f"{crc_hqx(data, 65535):04x}")


@cocotb.test()
async def b601_quad(dut):
    """All four engines reject an invalid magic, PARK, then use the guard and table."""
    async def tick(ui=0):
        dut.ui_in.value = ui
        await Timer(9, unit="ns")
        dut.clk.value = 1
        await Timer(10, unit="ns")
        dut.clk.value = 0
        await Timer(1, unit="ns")

    dut.uio_in.value = dut.clk.value = 0
    dut.ena.value = dut.rst_n.value = 0
    for _ in range(6):
        await tick()
    dut.ena.value = dut.rst_n.value = 1
    for _ in range(6):
        await tick()
    for byte in boot():
        await tick(byte)
        assert int(dut.uio_oe.value) == 0
    assert int(dut.uo_out.value) == 0x51
    await tick(0x40)

    observed = []
    for _ in range(80000):
        await tick()
        oe = int(dut.uio_oe.value)
        if oe:
            observed.append((oe, int(dut.uio_out.value) & oe))
        status = int(dut.uo_out.value)
        # Engine faults during the intentional rejections clear on PARK.
        assert not status & 0x30, hex(status)
        if status == 0xc1:
            break
    else:
        raise AssertionError(("B601 firmware timeout", status, observed[:12]))
    assert observed == [(1, 1), (1, 0), (2, 2), (2, 0), (4, 4), (4, 0), (8, 8), (8, 0)]
    dut.ena.value = 0
    await Timer(2, unit="ns")
    assert int(dut.uio_oe.value) == 0


async def step(dut, word=0, count=1):
    # CS, SCK and MOSI for lanes 0..3 occupy UI and the low UIO nibble.
    dut.ui_in.value = word & 255
    dut.uio_in.value = word >> 8
    for _ in range(count):
        await Timer(9, unit="ns")
        dut.clk.value = 1
        await Timer(10, unit="ns")
        dut.clk.value = 0
        await Timer(1, unit="ns")


async def start(dut, program):
    dut.clk.value = dut.ena.value = dut.rst_n.value = 0
    await step(dut, 0, 6)
    dut.rst_n.value = dut.ena.value = 1
    await step(dut, 0, 6)
    for symbol in boot(program):
        await step(dut, symbol)
        assert int(dut.uio_oe.value) == 0
    assert int(dut.uo_out.value) == 0x51
    await step(dut, 0x40)


@cocotb.test()
async def precise_trap(dut):
    """An unaligned SW to 0x4005 traps without setting the 0x4004 finish bit."""
    from struct import pack
    await start(dut, pack("<4I", 0x42b7, 0x100313, 0x62a2a3, 0x6f))
    for _ in range(96):
        await step(dut)
        assert int(dut.uo_out.value) & 1 == 0
        assert int(dut.uio_oe.value) == 0
    assert int(dut.uo_out.value) == 0xd0


@cocotb.test()
async def four_tables(dut):
    """Read every private table at five clock ticks per half-period on all four lanes."""
    table = [int(w, 16) & 255 for w in Path("../programs/v10/rom.hex").read_text().split()]
    assert len(table) == 128
    await start(dut, bytes.fromhex(Path("quad.code").read_text()))
    idle = 0x249
    await step(dut, idle, 10100)
    assert int(dut.uio_oe.value) == 0

    async def address(a, limit=24):
        await step(dut, 0, 32)
        for bit in range(23, 23-limit, -1):
            w = sum((((0x30000 | v) >> bit) & 1) << (3*i+2)
                    for i, v in enumerate(a))
            await step(dut, w, 5)
            await step(dut, w | (idle << 1), 5)
            assert int(dut.uio_oe.value) == 0

    # Withdraw all four chip selects partway through an address, then retry.
    await address([0x7f]*4, 17)
    await step(dut, idle, 32)
    assert int(dut.uio_oe.value) == 0
    for j in range(128):
        a = [(31*j + 3*i) % 128 for i in range(4)]
        await address(a)
        for bit in reversed(range(8)):
            expect = sum(((table[v] >> bit) & 1) << (i+4) for i, v in enumerate(a))
            await step(dut, 0, 5)
            for _ in range(5):
                assert int(dut.uio_oe.value) == 0xf0, (j, a, bit)
                assert int(dut.uio_out.value) & 0xf0 == expect, (j, a, bit, expect)
                await step(dut, idle << 1)
        await step(dut, 0, 32)
        await step(dut, idle, 32)
        assert int(dut.uio_oe.value) == 0
    # Asynchronous deselection masks the pad even during a response.
    await address([0]*4)
    await step(dut, 0, 5)
    assert int(dut.uio_oe.value) == 0xf0
    dut.ena.value = 0
    await Timer(2, unit="ns")
    assert int(dut.uio_oe.value) == 0 and int(dut.uio_out.value) == 0
    await step(dut, 0, 5)
    dut.ena.value = 1
    await step(dut, 0, 6)
    assert int(dut.uo_out.value) == 1 and int(dut.uio_oe.value) == 0


@cocotb.test()
async def fast_commands(dut):
    """Four independent write-enable latches plus all 128 dense ROM bytes."""
    table = [int(w, 16) & 255 for w in Path("../programs/v10/rom.hex").read_text().split()]
    await start(dut, bytes.fromhex(Path("fast.code").read_text()))
    idle = 0x249
    await step(dut, idle, 10100)

    def pins(response, bit, label):
        mask = sum((v is not None) << (i+4) for i, v in enumerate(response))
        expect = sum((((v or 0) >> bit) & 1) << (i+4) for i, v in enumerate(response))
        data = int(dut.uio_out.value)
        oe = int(dut.uio_oe.value)
        assert (oe, data & oe) == (mask, expect), (label, bit, response, mask, expect, oe, data)

    async def tx(words, bits, result=None):
        await step(dut, 0, 32)
        for n in reversed(range(bits)):
            w = sum(((v >> n) & 1) << (3*i+2) for i, v in enumerate(words))
            await step(dut, w, lo)
            assert int(dut.uio_oe.value) == 0
            await step(dut, w | (idle << 1), hi)
        if result is not None:
            for bit in reversed(range(8)):
                await step(dut, 0, lo-1)
                if lo == 6:
                    pins(result, bit, 'one earlier')
                await step(dut, 0)
                pins(result, bit, 'rising')
                await step(dut, idle << 1, hi)
                pins(result, bit, 'high')
        await step(dut, 0, 32)
        await step(dut, idle, 32)
        assert int(dut.uio_oe.value) == 0

    for lo, hi in [(6, 4), (5, 4)]:
        await tx([5]*4, 8, [0]*4)
        await tx([6, 4, 6, 4], 8)
        await tx([5]*4, 8, [2, 0, 2, 0])
        await tx([2, 3, 2, 3], 7)  # short WRDI or WREN
        await tx([4 << 8, 6 << 8]*2, 16)  # surplus clocks
        await tx([5]*4, 8, [2, 0, 2, 0])
        await tx([4, 6, 4, 6], 8)
        await tx([5]*4, 8, [0, 2, 0, 2])
        for j in range(128 if lo == 5 else 8):
            addresses = [(19*j+23*i) % 128 for i in range(4)]
            await tx([0x30000 | a for a in addresses], 24, [table[a] for a in addresses])
        await tx([0x30080, 0x3007f, 0x3017f, 0x30000], 24, [None, table[127], None, table[0]])
        await tx([5]*4, 8, [0, 2, 0, 2])
        await tx([4]*4, 8)
        await tx([5]*4, 8, [0]*4)
    # Reboot after setting all four latches. Start with all table contents
    # untrusted and verify that write-enable state cannot leak across images.
    await tx([6]*4, 8)
    await tx([5]*4, 8, [2]*4)
    await start(dut, bytes.fromhex(Path("fast.code").read_text()))
    await step(dut, idle, 10100)
    await tx([5]*4, 8, [0]*4)
