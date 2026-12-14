"""Public-pin CRC, isolation, dynamic leases and frame checks."""
from pathlib import Path
import hashlib,json
import cocotb
from cocotb.triggers import Timer
import peer

async def exercise(dut,speed):
    swap=speed==100
    def route(n):return ((n&15)<<4)|(n>>4) if swap else n
    def state():return tuple(int(x.value) for x in (dut.uo_out,dut.uio_out,dut.uio_oe))
    async def tick(ui=0,pads=0):
        dut.ui_in.value=ui;dut.uio_in.value=pads
        await Timer(9,unit='ns')
        dut.clk.value=1
        await Timer(10,unit='ns')
        dut.clk.value=0
        await Timer(1,unit='ns')
    async def wait_for(mask):
        for _ in range(30000):
            oe=state()[2]
            if oe==mask:return
            assert not oe or not mask
            await tick()
        raise AssertionError(('direction timeout',mask,state()))
    async def off():
        await wait_for(0);await tick();assert not state()[2]
    async def pulse():
        await wait_for(1);assert state()[1]==1;await off()
    async def stream():
        await wait_for(15);assert state()==(16,8,15)
        await tick(0x19,0xe0);assert state()[1]==13
        await tick(0,0xf0);assert state()==(0x3e,14,15)
        await tick(0x20,128);await tick(0,128);assert state()[0]==0x90
        await off()
    dut.ena.value=0;dut.rst_n.value=0;dut.clk.value=0
    for _ in range(4):await tick()
    assert state()==(0,0,0)
    dut.ena.value=1;dut.rst_n.value=1
    for _ in range(4):await tick()
    record=json.loads(Path('fixtures.json').read_text())[str(speed)]
    data=Path(f'{speed}.hex').read_bytes()
    assert hashlib.sha256(data).hexdigest()==record['boot']
    boot=[int(v,16) for v in data.splitlines()]
    if not swap:
        for v in boot[:-1]:await tick(v)
        await tick(boot[-1]^1);await tick(0x40)
        assert state()==(0x61,0,0)
        await tick(0x20)
        for _ in range(4):await tick()
        assert state()==(1,0,0)
    for v in boot:await tick(v)
    assert state()==(0x51,0,0)
    await tick(0x40)
    await pulse();await stream()
    await wait_for(route(15));assert route(state()[0])==0x90
    # The PL PHY exposed twelve 0x5 nibbles before 0xD at 10 Mb/s.
    # Replay this at both rates. Keep the original FCS and all observed
    # nibbles. The terminal is a separate entry with zero error flags.
    body = bytes.fromhex("02000000001102000000002288b5") + bytes(range(46))
    packet = peer.preamble + body + peer.fcs(body)
    expected = peer.symbols(packet, 4)[3:]
    received = []
    for pads in [0x40] * 3 + [0x40 | (d << 4) for d in peer.symbols(packet, 2)[6:]] + [0] * 6:
        for _ in range(100 // speed):
            status, dout, oe = map(route, state())
            assert oe == 15 and not (dout & 4)
            if status & 32:
                received.append((bool(dout & 8), status & 15))
            await tick(route(0x60), route(pads))
    assert received == [(False, n) for n in expected] + [(True, 0)], (
        speed, len(received), received[-2:])
    vectors=peer.make(speed,True)
    with Path(f'{speed}.trace').open('w') as f:
        for ui,pads in vectors[0]:
            status,dout,oe=state()
            assert route(oe)==15
            print(f'{route(status):02x} {route(dout):02x}',file=f)
            await tick(route(ui),route(pads))
    peer.inspect(speed,vectors,True)
    assert hashlib.sha256(Path(f'{speed}.trace').read_bytes()).hexdigest()==record['trace']
    await off();await stream();await pulse()
    for _ in range(500):await tick()
    assert state()[0]==0xc1 and not state()[2]
    dut.ena.value=0
    await Timer(2,unit='ns')
    assert state()==(0,0,0)

@cocotb.test()
async def crc_and_mac_10(dut):
    await exercise(dut,10)

@cocotb.test()
async def remapped_mac_100(dut):
    await exercise(dut,100)

@cocotb.test()
async def group_launch(dut):
    """One external enable transition per mask, including at gate level."""
    async def tick(ui=0):
        dut.ui_in.value=ui
        await Timer(9,unit="ns")
        dut.clk.value=1
        await Timer(10,unit="ns")
        dut.clk.value=0
        await Timer(1,unit="ns")
    dut.clk.value=0
    dut.ena.value=0
    dut.rst_n.value=0
    dut.uio_in.value=0
    for _ in range(4): await tick()
    dut.ena.value=1
    dut.rst_n.value=1
    for _ in range(4): await tick()
    for v in Path("group.hex").read_text().splitlines(): await tick(int(v,16))
    assert int(dut.uo_out.value)==0x51
    await tick(0x40)
    seen=[]
    length=0
    for _ in range(40000):
        await tick()
        oe=int(dut.uio_oe.value)
        if oe:
            assert oe==len(seen)+1 and int(dut.uio_out.value)==oe
            length+=1
        elif length:
            assert length==13
            seen.append(length)
            length=0
        if int(dut.uo_out.value)==0xc1: break
    assert int(dut.uo_out.value)==0xc1 and len(seen)==15 and not length,seen

async def replay_target(dut,name,idle):
    # Sample just after the rising edge, before the falling-edge pin stage.
    async def tick(ui=0,pads=idle,observe=False):
        dut.ui_in.value=ui
        dut.uio_in.value=pads
        await Timer(9,unit='ns')
        dut.clk.value=1
        await Timer(10,unit='ns')
        if observe:
            oe=int(dut.uio_oe.value)
            value=(int(dut.uo_out.value)<<16)|(oe<<8)|(int(dut.uio_out.value)&oe)
        dut.clk.value=0
        await Timer(1,unit='ns')
        return value if observe else 0
    dut.ena.value=0
    dut.rst_n.value=0
    dut.clk.value=0
    for _ in range(6): await tick()
    dut.ena.value=1
    dut.rst_n.value=1
    for _ in range(6): await tick()
    for line in Path(name+'.hex').read_text().splitlines():
        await tick(int(line,16))
    assert int(dut.uo_out.value)==0x51
    await tick(64)
    for _ in range(100000):
        if (await tick(observe=True))>>16 & 129==129:
            break
    else:
        raise AssertionError('firmware failed to arm')
    rows=iter(Path(name+'.vec').read_text().splitlines())
    for _ in range(int(next(rows))): await tick()
    for index,line in enumerate(rows):
        count,ui,pads,expected=line.split()
        for cycle in range(int(count)):
            value=await tick(int(ui,16),int(pads,16),True)
            assert value==int(expected,16),(name,index,cycle,hex(value),expected)
    dut.ena.value=0
    await tick()
    assert int(dut.uio_oe.value)==0

@cocotb.test()
async def eeprom_target(dut):
    await replay_target(dut,'eeprom',1)

@cocotb.test()
async def live_peripherals(dut):
    await replay_target(dut,'target',3)

@cocotb.test()
async def parallel_handshake(dut):
    await replay_target(dut,'parallel',255)


@cocotb.test()
async def four_mailboxes(dut):
    """Check the snapshots on four output lanes and firmware completion on UO."""
    async def tick(ui=0):
        dut.ui_in.value = ui
        await Timer(9, unit="ns")
        dut.clk.value = 1
        await Timer(10, unit="ns")
        dut.clk.value = 0
        await Timer(1, unit="ns")

    dut.clk.value = dut.uio_in.value = 0
    dut.ena.value = dut.rst_n.value = 0
    for _ in range(6):
        await tick()
    dut.ena.value = dut.rst_n.value = 1
    for _ in range(6):
        await tick()
    for entry in Path("mailboxes.hex").read_text().splitlines():
        await tick(int(entry, 16))
    assert int(dut.uo_out.value) == 0x51
    await tick(0x40)

    # Each column is one output lane. A TY instruction holds X bit 0 for a tick.
    words = [0x1234, 0x5ac3, 0x9669, 0xf00f]
    frames = [[0] * 4] + [words[i:] + words[:i] for i in range(4)]
    frames += [[words[1]] * 4, [0xaa55] + [words[0]] * 3, [0xaa55] * 4]
    expected = frames * 2
    bits = [*range(15, 7, -1), 8, *range(7, -1, -1)]
    frame = pos = 0
    for _ in range(60000):
        await tick()
        enable = int(dut.uio_oe.value)
        if enable:
            assert enable == 15 and frame < len(expected) and pos < len(bits)
            nibble = sum(((word >> bits[pos]) & 1) << i for i, word in enumerate(expected[frame]))
            assert int(dut.uio_out.value) == nibble, (frame, pos, nibble)
            pos += 1
        elif pos:
            assert pos == len(bits), (frame, pos)
            frame += 1
            pos = 0
        if int(dut.uo_out.value) == 0xc1:
            assert frame == len(expected) and pos == 0
            return
    raise AssertionError(("mailbox firmware failed to complete", frame, pos, dut.uo_out.value))
