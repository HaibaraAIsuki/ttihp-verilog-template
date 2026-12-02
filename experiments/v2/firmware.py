"""Experimental v2 firmware. Base encodings and programs remain compatible."""
from tools import assembler
from tools.programs import i2c_source, bit_period, delays


def encode_v2(op, args, labels, length):
    if op == "BRPIN":
        if len(args) != 3:
            raise assembler.AssemblyError("BRPIN expects a lane, level and target")
        lane = assembler.number(args[0],3)
        level = assembler.number(args[1],1)
        target = assembler.encode("JUMP", args[2:], labels, length) & 63
        return 0xd000 | lane << 10 | level << 9 | target
    if op == "FAIL":
        if args:
            raise assembler.AssemblyError("FAIL takes no operands")
        return 0xe000
    return assembler.encode(op, args, labels, length)


def assemble(source):
    return assembler.assemble(source, encoder=encode_v2)


def i2c_checked_source(read=False, address=0x52, khz=400):
    """Use a common STOP routine for success and NACK within 64 instructions."""
    base = i2c_source(read, address, khz)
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


def uart_rearm_source(baud=115200):
    """An unbounded search for a verified start bit with a bounded frame body."""
    bit = bit_period(baud)
    return f"""# Search indefinitely and re-arm after a short false start.
search:
BRPIN 1, 1, search
{delays(bit//2 - 1)}
BRPIN 1, 1, search
COUNT 8
data_bit:
{delays(bit - 2)}
SAMPLE 1, LSB
LOOP data_bit
{delays(bit - 2)}
EXPECT 1, 1
END
"""


def i2c_checked(read=False, address=0x52, khz=400):
    return assemble(i2c_checked_source(read, address, khz))


def spi_target_source(mode=0):
    """One 8-bit full-duplex peripheral exchange under externally driven SCK."""
    if mode not in range(4):
        raise ValueError("SPI mode must be 0 through 3")
    idle, cpha = mode >> 1, mode & 1
    active = 1 - idle
    leading = f"""leading:
BRPIN 3, 1, short_frame
BRPIN 0, {idle}, leading
"""
    trailing = f"""trailing:
BRPIN 3, 1, short_frame
BRPIN 0, {active}, trailing
"""
    return f"""# SPI peripheral, mode {mode}, single eight-bit transaction.
# Same wire positions as the controller program. Only MISO (lane 2) is driven.
# Wait for CS low. External peer guarantees an idle SCK before asserting CS.
WAIT 3, 0, 512
EXPECT 0, {idle}
COUNT 8
bit:
""" + (leading + "TXBIT 2, MSB\n" + trailing + "SAMPLE 1, MSB\n" if cpha else
       "TXBIT 2, MSB\n" + leading + "SAMPLE 1, MSB\n" + trailing) + """LOOP bit
DRIVE 4, 0, 0
WAIT 3, 1, 512
END
short_frame:
FAIL
"""


def i2c_target_source(address=0x52, read=False):
    """One addressed byte as I2C target with separate read/write images."""
    if not 8 <= address <= 0x77:
        raise ValueError("use an ordinary 7-bit address in 0x08..0x77")
    common = f"""# Single-byte I2C target at 0x{address:02x}. CONFIG = 3. SDA is open-drain.
# Find a high-to-low SDA transition while SCL stays high. Ignore other addresses.
idle:
BRPIN 0, 0, idle
BRPIN 1, 0, idle
wait_start:
BRPIN 0, 0, idle
BRPIN 1, 1, wait_start
BRPIN 0, 0, idle
WAIT 0, 0, 512
"""
    address_byte = address << 1 | int(read)
    for i in range(7,-1,-1):
        common += f"CALL high\nBRPIN 1, {1-(address_byte >> i & 1)}, idle\nCALL low\n"
    common += """# Acknowledge the matching address and selected transfer direction.
DRIVE 2, 0, 2
CALL high
CALL low
DRIVE 2, 2, 2
COUNT 8
bit:
"""
    data = """TXBIT 1, MSB
CALL high
CALL low
LOOP bit
DRIVE 2, 2, 2
CALL high
EXPECT 1, 1
CALL low
""" if read else """CALL high
SAMPLE 1, MSB
CALL low
LOOP bit
DRIVE 2, 0, 2
CALL high
CALL low
DRIVE 2, 2, 2
"""
    return common + data + """# Controller ends the transfer. Any additional SCL pulse before STOP faults.
CALL high
EXPECT 1, 0
stop:
BRPIN 0, 0, bad_stop
BRPIN 1, 0, stop
END
bad_stop:
FAIL
high:
WAIT 0, 1, 512
RET
low:
WAIT 0, 0, 512
RET
"""
