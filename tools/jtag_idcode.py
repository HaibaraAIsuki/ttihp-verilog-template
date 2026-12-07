"""Single-TAP IDCODE demonstration using the v3 RX queue."""
from .assembler import assemble
from .host import RUNNING, DONE, FAULT


def idcode_source():
    return """# Target implements a 32-bit IDCODE selected by Test-Logic-Reset.
# Lane order TCK, TMS, TDI, TDO. TDI stays low for this read.
DRIVE 7, 2, 7
COUNT 5
tap_reset:
CALL clock
LOOP tap_reset
DRIVE 2, 0, 2
CALL clock
DRIVE 2, 2, 2
CALL clock
DRIVE 2, 0, 2
CALL clock
CALL clock
# First 24 DR bits use a byte routine. RX can pause indefinitely with TCK low.
CALL byte
CALL byte
CALL byte
COUNT 7
last_byte:
SAMPLE 3, LSB
CALL clock
LOOP last_byte
# Simultaneously shift the 32nd bit and exit Shift-DR.
SAMPLE 3, LSB
DRIVE 2, 2, 2
CALL clock
RXPUT FOREVER
CALL clock
DRIVE 2, 0, 2
CALL clock
END

clock:
DRIVE 1, 1, 1
DELAY 24
DRIVE 1, 0, 1
DELAY 22
RET

byte:
COUNT 8
bit:
SAMPLE 3, LSB
DRIVE 1, 1, 1
DELAY 24
DRIVE 1, 0, 1
DELAY 23
LOOP bit
RXPUT FOREVER
RET
"""


def idcode_image():
    return assemble(idcode_source())


def read_idcode(host,polls):
    if polls<=0: raise ValueError("poll budget must be positive")
    host.load(idcode_image())
    host.start()
    data=bytearray()
    for _ in range(polls):
        status=host.status()
        if status==FAULT: raise RuntimeError("JTAG engine fault")
        if status not in (RUNNING,DONE): raise RuntimeError("unexpected engine status")
        value=host.pop()
        if value is not None:
            data.append(value)
            if len(data)>4: raise RuntimeError("too many IDCODE bytes")
        elif status==DONE:
            if len(data)!=4: raise ValueError("expected four IDCODE bytes")
            word=int.from_bytes(data,'little')
            if not word&1 or word==0xffffffff:
                raise ValueError("unrecognizable single-TAP IDCODE")
            return word
    host.abort()
    raise TimeoutError("IDCODE host deadline")
