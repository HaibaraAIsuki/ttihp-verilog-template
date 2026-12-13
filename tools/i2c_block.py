# SPDX-License-Identifier: Apache-2.0
"""Generate a fixed-length I2C register-block read for the 256-word engine."""
from .programs import i2c_source
from .resident import link


def source(length=6, address=0x52, khz=400):
    if type(length) is not int or not 1 <= length <= 255:
        raise ValueError("length must be 1 through 255")
    base = i2c_source(True,address,khz)
    prefix, body = base.split("COUNT 8\nread_bit:\n",1)
    bit, body = body.split("LOOP read_bit\n",1)
    final, stop = body.split("# One iteration",1)
    low_scl, high_scl = (240,254) if khz == 100 else (69,50)
    ack = f"""ack_another:
DRIVE 2, 0, 2
DELAY {low_scl}
DRIVE 1, 1, 1
WAIT 0, 1, 512
DELAY {high_scl}
DRIVE 1, 0, 1
DRIVE 2, 2, 2
JUMP next_byte
"""
    # LOOP uses the only counter for the block length. A shared single-bit
    # subroutine leaves it untouched, allowing any length at one code size.
    return (prefix + f"COUNT {length}\nnext_byte:\n" + "CALL receive_bit\n"*8
            + "# If the host is late, wait here with SCL held low.\n"
            + "RXPUT FOREVER\nLOOP ack_another\n" + final + "# One iteration" + stop
            + "\n" + ack + "\nreceive_bit:\n" + bit + "RET\n")


def image(length=6, address=0x52, khz=400):
    return link([("block_read",source(length,address,khz))])[0]
