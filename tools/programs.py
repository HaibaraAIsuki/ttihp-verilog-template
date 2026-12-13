"""Generate editable PPE-1 program families. Rates assume a 50 MHz engine clock."""
from .assembler import assemble


def delays(cycles):
    """Split time-only instructions at the 4096-cycle immediate limit."""
    if cycles < 0:
        raise ValueError("negative delay")
    parts = []
    while cycles:
        part = min(4096, cycles)
        parts.append(f"DELAY {part}")
        cycles -= part
    return "\n".join(parts)


def bit_period(baud):
    if baud not in (9600, 115200):
        raise ValueError("UART examples support 9600 or 115200 baud")
    return round(50_000_000 / baud)


def uart_rx_source(baud=115200):
    bit = bit_period(baud)
    return f"""# UART RX, 8N1, {baud} baud. Deliver one frame per START.
# Launch within 512 observation clocks before the start edge.
WAIT 1, 0, 512
{delays(bit//2 - 1)}
EXPECT 1, 0
COUNT 8
bits:
{delays(bit-2)}
SAMPLE 1, LSB
LOOP bits
{delays(bit-2)}
EXPECT 1, 1
END
"""


def uart_tx_source(baud=115200):
    bit = bit_period(baud)
    return f"""# UART TX, 8N1, {baud} baud. DATA supplies the frame.
DRIVE 0x1, 0x1, 0x1
COUNT 8
DRIVE 0x1, 0x0, 0x1
{delays(bit-1)}
bits:
TXBIT 0, LSB
{delays(bit-2)}
LOOP bits
DRIVE 0x1, 0x1, 0x1
{delays(bit-1)}
DRIVE 1, 1, 0
END
"""


def spi_source(mode=0):
    if mode not in range(4):
        raise ValueError("SPI mode must be 0 through 3")
    idle = mode >> 1
    active = 1 - idle
    prefix = f"""# SPI mode {mode}, 1 MHz, eight MSB-first bits. DATA to MOSI, result from MISO.
# Peer uses a pull-up on CS. Assert select after idle polarity settles.
DRIVE 0xb, {8+idle}, 0xb
DELAY 25
DRIVE 8, 0, 8
COUNT 8
"""
    if mode & 1:
        body = f"""DELAY 23
bits:
DRIVE 1, {active}, 1
TXBIT 1, MSB
DELAY 23
DRIVE 1, {idle}, 1
SAMPLE 2, MSB
DELAY 22
LOOP bits
"""
    else:
        body = f"""bits:
TXBIT 1, MSB
DELAY 22
DRIVE 1, {active}, 1
SAMPLE 2, MSB
DELAY 23
DRIVE 1, {idle}, 1
LOOP bits
"""
    return prefix + body + f"""DELAY 25
DRIVE 8, 8, 8
DELAY 25
# Keep inactive CS and SCK values stable while their enables drop.
DRIVE 9, {8+idle}, 0
END
"""


def pulse_rx_source():
    return """# Pulse receiver. Eight LSB-first symbols, high for 8 or 24 ticks in a 32-tick slot.
# Sample 16 cycles after each synchronized rising edge. WAIT bounds the gap.
COUNT 8
symbol:
WAIT 0, 1, 512
DELAY 15
SAMPLE 0, LSB
WAIT 0, 0, 512
LOOP symbol
END
"""


def uart_rx(baud=115200):
    return assemble(uart_rx_source(baud))


def uart_tx(baud=115200):
    return assemble(uart_tx_source(baud))


def spi(mode=0):
    return assemble(spi_source(mode))


def pulse_rx():
    return assemble(pulse_rx_source())


def legacy_i2c_source(read=False, address=0x52, khz=400):
    if not 0 <= address < 128 or khz not in (100, 400):
        raise ValueError("expected a 7-bit address at 100 or 400 kHz")
    # Leave sufficient low/high time at the bus. A released SCL must actually
    # rise before starting its high interval. Slow rises and stretch slow SCL.
    low, high, free = (240, 254, 245) if khz == 100 else (69, 50, 70)
    high_clock = f"""DRIVE 1, 1, 1
WAIT 0, 1, 512
DELAY {high}
"""
    prefix = f"""# I2C controller, 7-bit address 0x{address:02x}, {khz} kHz class.
# CONFIG must set open-drain bits 0 and 1. Both lines have external pull-ups.
DRIVE 3, 3, 3
WAIT 0, 1, 512
WAIT 1, 1, 512
DELAY {free}
DRIVE 2, 0, 2
DELAY {high}
DRIVE 1, 0, 1
TXIMM {address << 1}
CALL write_byte
TXRELOAD
CALL write_byte
"""
    repeat_read = f"""# Repeated START after the host-supplied register byte.
DRIVE 2, 2, 2
DELAY {low}
{high_clock}DRIVE 2, 0, 2
DELAY {high}
DRIVE 1, 0, 1
TXIMM {(address << 1) | 1}
CALL write_byte
DRIVE 2, 2, 2
COUNT 8
read_bit:
DELAY {low}
{high_clock}SAMPLE 1, MSB
DRIVE 1, 0, 1
LOOP read_bit
# Final NACK: SDA stays released for the ninth high period.
DELAY {low}
{high_clock}DRIVE 1, 0, 1
"""
    stop = f"""# STOP. Keep both drivers released for the final bus-free interval.
DRIVE 2, 0, 2
DELAY {low}
{high_clock}DRIVE 2, 2, 2
DELAY {free}
END
"""
    write_byte = f"""write_byte:
COUNT 8
write_bit:
TXBIT 1, MSB
DELAY {low}
{high_clock}DRIVE 1, 0, 1
LOOP write_bit
DRIVE 2, 2, 2
DELAY {low}
{high_clock}EXPECT 1, 0
DRIVE 1, 0, 1
RET
"""
    return prefix + (repeat_read if read else "") + stop + write_byte


def i2c_source_v2(read=False, address=0x52, khz=400):
    """Use a common STOP routine for success and NACK within 64 instructions."""
    base = legacy_i2c_source(read, address, khz)
    # START establishes all drivers released. No need to repeat the release.
    base = base.replace("DRIVE 3, 3, 3\n", "", 1)
    before, stop_and_write = base.split("# STOP. ", 1)
    stop_and_write = stop_and_write.replace("END\n", "LOOP failure\nEND\n", 1)
    stop_and_write = stop_and_write.replace("EXPECT 1, 0\n", "BRPIN 1, 1, nack\n")
    return before + """# One iteration falls through to END after STOP.
COUNT 1
stop:
# STOP. """ + stop_and_write + """
nack:
# A receiver NACKed. Finish the ACK clock and issue STOP before reporting it.
DRIVE 1, 0, 1
COUNT 2
JUMP stop
failure:
FAIL
"""



def i2c_source(read=False, address=0x52, khz=400):
    """Confirm an actual SDA high after STOP before starting the bus-free timer."""
    source = i2c_source_v2(read, address, khz)
    # write_byte returns while SCL is low and SDA is already released.
    source = source.replace(
        "# Repeated START after the host-supplied register byte.\nDRIVE 2, 2, 2\n",
        "# Repeated START; write_byte already released SDA.\n")
    begin, end = source.index("# STOP."), source.index("write_byte:")
    stop = source[begin:end].replace(
        "DRIVE 2, 2, 2\nDELAY", "DRIVE 2, 2, 2\nWAIT 1, 1, 512\nDELAY")
    return source[:begin]+stop+source[end:]


def legacy_i2c_write(address=0x52, khz=400):
    return assemble(legacy_i2c_source(False, address, khz))


def legacy_i2c_read(address=0x52, khz=400):
    return assemble(legacy_i2c_source(True, address, khz))


def i2c_write(address=0x52, khz=400):
    return assemble(i2c_source(False, address, khz))


def i2c_read(address=0x52, khz=400):
    return assemble(i2c_source(True, address, khz))


def jtag_source(nbits=8, ir=2, ir_bits=4):
    if not (1 <= nbits <= 8 and 1 <= ir_bits <= 8 and 0 <= ir < 1 << ir_bits):
        raise ValueError("expected 1..8 scan bits and IR value within declared width")
    entry = """# JTAG controller, lanes TCK/TMS/TDI/TDO = 0/1/2/3.
# Scan IR then DR, both LSB first. Last DR bit overlaps Exit1.
DRIVE 7, 2, 7
COUNT 5
reset_tap:
CALL clock
LOOP reset_tap
DRIVE 2, 0, 2
CALL clock
DRIVE 2, 2, 2
CALL clock
CALL clock
DRIVE 2, 0, 2
CALL clock
CALL clock
"""
    def shift(count, receive, label):
        sample = "SAMPLE 3, LSB\n" if receive else ""
        prefix = ""
        if count > 1:
            prefix = f"COUNT {count-1}\n{label}:\nTXBIT 2, LSB\n{sample}CALL clock\nLOOP {label}\n"
        return prefix + f"DRIVE 2, 2, 2\nTXBIT 2, LSB\n{sample}CALL clock\n"

    # Exit1-IR -> Update-IR -> Select-DR -> Capture-DR -> Shift-DR.
    enter_dr = """CALL clock
CALL clock
DRIVE 2, 0, 2
CALL clock
CALL clock
TXRELOAD
"""
    finish = """CALL clock
DRIVE 2, 0, 2
CALL clock
END

clock:
DRIVE 1, 1, 1
DELAY 24
DRIVE 1, 0, 1
DELAY 22
RET
"""
    return entry + f"TXIMM {ir}\n" + shift(ir_bits, False, "ir_bit") + enter_dr + shift(nbits, True, "dr_bit") + finish


def jtag_scan(nbits=8, ir=2, ir_bits=4):
    return assemble(jtag_source(nbits, ir, ir_bits))
