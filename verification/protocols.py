"""Independent pin-level peers for the UART, SPI, I2C, JTAG and pulse firmware."""
import argparse
from collections import Counter
from pathlib import Path
import random

from tools.programs import (bit_period, uart_rx, uart_tx, spi, i2c_read,
                            i2c_write, legacy_i2c_read, legacy_i2c_write, jtag_scan, pulse_rx)
from verification.engine_sim import Engine, check_terminal
from verification.i2c_peer import i2c_transfer


def wire(state, peer):
    return ((state & 255) | ~(state >> 8 & 255)) & peer & 255


def uart_input(d, byte, period, phase, *, stop=1, false_start=False):
    """Each edge is rounded from elapsed sender time, independent of receiver."""
    d.pins(0xff)
    d.step(3)
    d.start()
    lead = 10 + phase // 20
    d.step(lead)
    sequence = [0] + [byte >> i & 1 for i in range(8)] + [stop]
    for i, bit in enumerate(sequence):
        d.pins(0xff if bit else 0xfd)
        earlier = round(i*period + (phase % 20)/20)
        later = round((i+1)*period + (phase % 20)/20)
        if false_start and i == 0:
            d.step(1)
            d.pins(0xff)
            d.step(later - earlier - 1)
        else:
            d.step(later - earlier)
    d.pins(0xff)
    d.step(2*round(period))
    return d.state


def uart_output(d, byte, period):
    """Decode the generated wire at each 8N1 bit centre using idle-high bias."""
    d.pins(0xff)
    d.start(byte)
    for _ in range(8):
        d.step(20, watch=True)
        if not wire(d.state, 0xff) & 1:
            break
    else:
        raise AssertionError("UART missing start")
    start = d.time
    d.step(period//2)
    assert not wire(d.state, 0xff) & 1
    observed = 0
    for i in range(8):
        d.step(period)
        observed |= (wire(d.state, 0xff) & 1) << i
    d.step(period)
    assert wire(d.state, 0xff) & 1, "invalid stop"
    assert d.state & 0x100, "UART stopped driving before the stop-bit centre"
    until = d.time+period+8
    while d.time<until and d.state>>24==1:
        old=d.state
        d.step(until-d.time,watch=True)
        if old&0x100 and not d.state&0x100:
            assert d.state&1, "UART release changed idle data and output enable together"
    check_terminal(d.state)
    assert observed == byte
    return start


def pulse_input(d, byte, short=8, long=24, slot=32):
    d.pins(0xfe)
    d.step(3)
    d.start()
    d.step(8)
    for i in range(8):
        duration = long if byte >> i & 1 else short
        d.pins(0xff)
        d.step(duration)
        d.pins(0xfe)
        d.step(slot-duration)
    check_terminal(d.state, byte)


def spi_transfer(d, byte, reply, mode, miso_lag=0):
    cpol, cpha = mode >> 1, mode & 1
    peer = 15 ^ ((1-cpol) << 0)  # idle clock follows configured bias
    peer |= 1  # peer cannot drive low on the controller output
    d.pins(peer)
    d.start(byte)
    old_sck = cpol
    selected = False
    bits = []
    edges = []
    selects = []
    launches = 0
    prev_state = d.state
    end = d.time + 1000
    # Idle levels on undriven SCK/CS are CPOL/high.
    while d.time < end and d.state >> 24 == 1:
        state = d.step(100, watch=True)
        oe = state >> 8 & 15
        out = state & 15
        if prev_state&0x800 and not state&0x800:
            assert state&8 and prev_state&8, "CS inactive value must precede and survive driver release"
        prev_state = state
        cs = (out >> 3) & 1 if oe & 8 else 1
        sck = out & 1 if oe & 1 else cpol
        if cs == 0 and not selected:
            assert sck == cpol
            selected = True
            selects.append(d.time)
            if not cpha:
                peer = (peer & ~4) | ((reply >> 7) << 2)
                d.pins(peer)
                launches = 1
        if selected and sck != old_sck:
            leading = sck != cpol
            edges.append(d.time)
            if leading != bool(cpha):
                assert oe & 2
                bits.append((out >> 1) & 1)
            elif launches < 8:
                if miso_lag:
                    d.step(miso_lag)
                peer = (peer & ~4) | ((reply >> (7-launches) & 1) << 2)
                d.pins(peer)
                launches += 1
        if cs == 1 and selected:
            assert sck == cpol
            selects.append(d.time)
            selected = False
        old_sck = sck
    check_terminal(d.state, reply)
    assert len(selects) == 2 and len(edges) == 16 and len(bits) == 8
    assert edges[0] > selects[0] and selects[1] > edges[-1]
    assert all(b-a == 25 for a, b in zip(edges, edges[1:])), edges
    assert bits == [byte >> k & 1 for k in range(7, -1, -1)]


TAP = {
    "reset": ("idle", "reset"), "idle": ("idle", "select_dr"),
    "select_dr": ("capture_dr", "select_ir"), "capture_dr": ("shift_dr", "exit1_dr"),
    "shift_dr": ("shift_dr", "exit1_dr"), "exit1_dr": ("pause_dr", "update_dr"),
    "pause_dr": ("pause_dr", "exit2_dr"), "exit2_dr": ("shift_dr", "update_dr"),
    "update_dr": ("idle", "select_dr"), "select_ir": ("capture_ir", "reset"),
    "capture_ir": ("shift_ir", "exit1_ir"), "shift_ir": ("shift_ir", "exit1_ir"),
    "exit1_ir": ("pause_ir", "update_ir"), "pause_ir": ("pause_ir", "exit2_ir"),
    "exit2_ir": ("shift_ir", "update_ir"), "update_ir": ("idle", "select_dr"),
}


def jtag_transfer(d, nbits, op, ir_width, byte, reply, initial="reset", tdo_lag=0):
    """A TAP responder with LSB-first IR and DR shift registers."""
    tap = initial
    shift = 0
    ir_updates, dr_updates = [], []
    ir_samples, dr_samples = [], []
    edges = []
    d.pins(15)
    d.start(byte)
    old_tck = 0
    end = d.time + 5000
    while d.time < end and d.state >> 24 == 1:
        state = d.step(128, watch=True)
        out, oe = state & 15, state >> 8 & 15
        tck = out & oe & 1
        if tck != old_tck:
            edges.append((d.time, tck))
            if tck:
                tms, tdi = out >> 1 & 1, out >> 2 & 1
                if tap == "capture_ir":
                    shift = 1  # mandatory IR capture low bits ...01
                elif tap == "capture_dr":
                    shift = reply
                elif tap == "shift_ir":
                    ir_samples.append(tdi)
                    shift = shift >> 1 | (tdi << (ir_width-1))
                elif tap == "shift_dr":
                    dr_samples.append(tdi)
                    shift = shift >> 1 | (tdi << (nbits-1))
                tap = TAP[tap][tms]
                if tap == "reset":
                    ir_samples.clear()
                    dr_samples.clear()
                    ir_updates.clear()
                    dr_updates.clear()
            elif tap in ("shift_ir", "shift_dr"):
                if tdo_lag:
                    d.step(tdo_lag)
                d.pins(7 | ((shift & 1) << 3))
            elif tap == "update_ir":
                ir_updates.append(shift)
            elif tap == "update_dr":
                dr_updates.append(shift)
        old_tck = tck
    check_terminal(d.state, (reply & ((1 << nbits)-1)) << (8-nbits))
    assert tap == "idle", tap
    assert ir_updates == [op] and dr_updates == [byte & ((1<<nbits)-1)], (ir_updates, dr_updates)
    assert len(ir_samples) == ir_width and len(dr_samples) == nbits
    assert all(b[0]-a[0] >= 25 for a,b in zip(edges,edges[1:])), edges


def run_basic(d, rounds, rng, legacy=False):
    counts = Counter()
    for baud in (9600, 115200):
        ideal = 50_000_000/baud
        for role in ("rx", "tx"):
            d.load(uart_rx(baud) if role == "rx" else uart_tx(baud))
            for i in range(rounds):
                byte = i % 256 if i < 256 else rng.randrange(256)
                if role == "rx":
                    offset = (-0.02, 0, +0.02)[i % 3]
                    state = uart_input(d, byte, ideal*(1+offset), (i*7)%20)
                    check_terminal(state, byte)
                else:
                    uart_output(d, byte, bit_period(baud))
                counts[f"uart_{role}_{baud}"] += 1
        for flag in ("false_start","framing","idle_timeout"):
            d.load(uart_rx(baud))
            if flag == "idle_timeout":
                d.pins(0xff)
                d.step(3)
                d.start()
                d.step(520)
            else:
                uart_input(d, 0x8d, ideal, 1, stop=flag != "framing", false_start=flag == "false_start")
            check_terminal(d.state, fault=True)
            counts[flag] += 1
    for mode in range(4):
        d.load(spi(mode))
        for i in range(rounds):
            spi_transfer(d, i % 256, rng.randrange(256), mode, i%24)
            counts[f"spi_mode{mode}"] += 1
    for nbits in range(1,9):
        for ir_width in (1,4,8):
            op = rng.randrange(1 << ir_width)
            d.load(jtag_scan(nbits,op,ir_width))
            for _ in range(max(1,rounds//8)):
                jtag_transfer(d,nbits,op,ir_width,rng.randrange(256),rng.randrange(1<<nbits),rng.choice(list(TAP)),tdo_lag=rng.randrange(20))
                counts["jtag"] += 1
    for khz in (100, 400):
        for read in (False, True):
            build = ((legacy_i2c_read if read else legacy_i2c_write) if legacy else
                     (i2c_read if read else i2c_write))
            for i in range(rounds):
                # Verify all data bytes across ordinary, repeated START, stretch
                # at varied bit positions, and address fields separate from DATA.
                address = (0x11 + i) % 0x70 + 8
                data = i % 256
                d.load(build(address,khz),3)
                i2c_transfer(d, register=data, reply=data ^ 0x59, address=address, read=read,
                             khz=khz, stretch_at=1+i%18, stretch=i%510)
                counts[f"i2c_{'read' if read else 'write'}_{khz}"] += 1
            for nack in range(2+read):
                d.load(build(khz=khz),3)
                i2c_transfer(d,read=read,khz=khz,nack=nack,graceful=not legacy)
                counts['i2c_nack'] += 1
            for stuck in (1,2,3):
                d.load(build(khz=khz),3)
                i2c_transfer(d,read=read,khz=khz,stuck=stuck)
                counts['i2c_bus_stuck'] += 1
            for stretch in (508,509,510,511,512,600):
                d.load(build(khz=khz),3)
                i2c_transfer(d,read=read,khz=khz,stretch_at=3,stretch=stretch)
                counts['i2c_stretch_boundary'] += 1
    d.load(pulse_rx())
    for i in range(rounds):
        pulse_input(d, i % 256, rng.randint(6,10), rng.randint(22,26))
        counts["pulse"] += 1
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library", type=Path, default=Path("runs/verification/engine.so"))
    parser.add_argument("--rounds", type=int, default=256)
    parser.add_argument("--seed", type=int, default=0x50504531)
    parser.add_argument("--legacy-i2c",action="store_true",help="exercise the v1 immediate-fault I2C images")
    args = parser.parse_args()
    rng = random.Random(args.seed)
    d = Engine(args.library)
    try:
        counts = run_basic(d,args.rounds,rng,args.legacy_i2c)
    finally:
        d.close()
    print(f"PASS seed={args.seed} comparisons={sum(counts.values())}")
    for name, count in counts.items():
        print(name,count)


if __name__ == "__main__":
    main()
