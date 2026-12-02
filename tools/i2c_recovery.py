"""I²C bus-clear program for a single controller with exclusive bus ownership."""
from .assembler import assemble


def bus_clear_source(khz=100):
    """Generate a 50 MHz standard-/fast-mode recovery image. SCL0 and SDA1."""
    if khz not in (100,400):
        raise ValueError("select 100 or 400 kHz")
    # Include the instruction overhead at the shortest regular clock period.
    low, high, free = (241,255,245) if khz == 100 else (70,51,70)
    return f"""# NXP UM10204 3.1.16 bus clear. 50 MHz, {khz} kHz ceiling.
# CONFIG 0x03 (or 0x33 with the v4c+ input filter). SCL0 / SDA1.
# The host must own the bus exclusively and let external inputs settle first.
WAIT 0, 1, 512
BRPIN 1, 1, idle
COUNT 9
pulse:
DRIVE 1, 0, 1
DELAY {low}
DRIVE 1, 1, 1
WAIT 0, 1, 512
DELAY {high}
BRPIN 1, 1, stop
LOOP pulse
# Last opportunity for SDA to float high, with SCL already released.
WAIT 1, 1, 512
stop:
# SCL must be observably low before pulling SDA down to prepare STOP.
DRIVE 1, 0, 1
WAIT 0, 0, 512
DELAY 16
DRIVE 2, 0, 2
DELAY {low}
DRIVE 1, 1, 1
WAIT 0, 1, 512
DELAY {high}
DRIVE 2, 2, 2
WAIT 1, 1, 512
# Include bus-free time after actual SDA release.
idle:
DELAY {free}
EXPECT 0, 1
EXPECT 1, 1
END
"""


def bus_clear_image(khz=100):
    return assemble(bus_clear_source(khz))
