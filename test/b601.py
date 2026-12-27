"""Check 2+2 profile selection through public pins on RTL and gate netlists."""
from binascii import crc_hqx
from pathlib import Path

import cocotb
from cocotb.triggers import Timer


def boot():
    # The fixture stores only the linked bytes of the little-endian image.
    binary = bytes.fromhex(Path("b601.code").read_text())
    assert 0 < len(binary) <= 3584
    binary = binary.ljust(4096, b"\xa5")
    data = b"".join(binary[i:i+4][::-1] for i in range(0, 4096, 4))
    yield from (0x80 | int(n, 16) for n in data.hex())
    yield from (0x90 | int(n, 16) for n in f"{crc_hqx(data, 65535):04x}")


@cocotb.test()
async def b601_pair(dut):
    """PPE0/1 use a guard and table. PPE2/3 reject B601, PARK and run legacy code."""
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
        # Engine faults during the two intentional rejections clear on PARK.
        assert not status & 0x30, hex(status)
        if status == 0xc1:
            break
    else:
        raise AssertionError(("B601 firmware timeout", status, observed[:12]))
    assert observed == [(1, 1), (1, 0), (2, 2), (2, 0), (4, 4), (8, 8)]
    dut.ena.value = 0
    await Timer(2, unit="ns")
    assert int(dut.uio_oe.value) == 0
