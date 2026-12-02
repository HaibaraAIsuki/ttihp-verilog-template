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
