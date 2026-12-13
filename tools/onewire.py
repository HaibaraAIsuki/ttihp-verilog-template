"""Single-drop, standard-speed 1-Wire Read ROM demo for the PPE-1 v3 ISA."""
from .assembler import assemble
from .host import RUNNING, DONE, FAULT


def read_rom_source(low_ticks=100):
    """50 MHz engine, externally powered DS18B20, open-drain DQ on lane 0."""
    if not isinstance(low_ticks, int) or isinstance(low_ticks, bool) or not 50 <= low_ticks <= 650:
        raise ValueError("read slot drive-low interval must be 50..650 clocks at 50 MHz")
    return f"""# One externally powered DS18B20 on DQ0. CONFIG 1, pull up DQ externally.
# Verify idle, issue reset, sample the presence overlap, and wait for recovery.
EXPECT 0, 1
DRIVE 1, 0, 1
COUNT 6
reset_low:
DELAY 4096
LOOP reset_low
DRIVE 1, 1, 1
DELAY 3500
EXPECT 0, 0
COUNT 6
reset_high:
DELAY 3700
LOOP reset_high
EXPECT 0, 1

# Read ROM 0x33 travels least significant bit first, 1100 repeated twice.
COUNT 2
command:
CALL write_one
CALL write_one
CALL write_zero
CALL write_zero
LOOP command

# One hardware loop counter and one return address. Repeat the byte call eight
# times so the subroutine can use the counter on the eight bit slots.
CALL read_byte
CALL read_byte
CALL read_byte
CALL read_byte
CALL read_byte
CALL read_byte
CALL read_byte
CALL read_byte
END

write_one:
DRIVE 1, 0, 1
DELAY 299
DRIVE 1, 1, 1
DELAY 3197
RET

write_zero:
DRIVE 1, 0, 1
DELAY 3149
DRIVE 1, 1, 1
DELAY 347
RET

read_byte:
COUNT 8
read_bit:
DRIVE 1, 0, 1
DELAY {low_ticks-1}
DRIVE 1, 1, 1
DELAY {723-low_ticks}
SAMPLE 0, LSB
DELAY 2772
EXPECT 0, 1
LOOP read_bit
# Backpressure pauses only after a complete byte with DQ released high.
RXPUT FOREVER
RET
"""


def read_rom_image(low_ticks=100):
    return assemble(read_rom_source(low_ticks))


def crc8(data):
    """Dallas/Maxim CRC-8. Reflect input bit order and start at zero."""
    crc=0
    for value in data:
        if not 0 <= value <= 255: raise ValueError("expected bytes")
        for _ in range(8):
            mix=(crc^value)&1
            crc=(crc>>1)^(0x8c if mix else 0)
            value >>= 1
    return crc


def validate_ds18b20(rom):
    rom=bytes(rom)
    if len(rom)!=8:
        raise ValueError("expected 8 ROM bytes")
    if crc8(rom[:7])!=rom[7]:
        raise ValueError("ROM CRC mismatch")
    if rom[0]!=0x28:
        raise ValueError("unexpected DS18B20 family code")
    return rom


def read_rom(host, polls):
    """Load the image and collect the entire FIFO response before validating."""
    if polls < 1: raise ValueError("poll budget must be positive")
    host.load(read_rom_image(),open_drain=1)
    host.start()
    data=[]
    for _ in range(polls):
        status=host.status()
        if status==FAULT: raise RuntimeError("1-Wire transaction fault")
        if status not in (RUNNING,DONE): raise RuntimeError("unexpected engine status")
        b=host.pop()
        if b is not None:
            data.append(b)
            if len(data)>8: raise RuntimeError("more than 8 ROM bytes")
        if status==DONE and b is None: return validate_ds18b20(data)
    host.abort()
    raise TimeoutError("host deadline while reading 1-Wire ROM")
