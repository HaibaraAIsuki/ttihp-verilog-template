# SPDX-License-Identifier: Apache-2.0
"""SMBus Read Byte / Word with PEC and a PMBus Linear16 telemetry client."""
from tools.i2c_block import source as block_source
from tools.resident import link

VOUT_MODE = 0x20
READ_VOUT = 0x8B


def pec(data):
    """SMBus CRC-8, x^8+x^2+x+1, initial value zero, MSB first."""
    check = 0
    for x in bytes(data):
        check ^= x
        for _ in range(8):
            check = ((check << 1) ^ (7 if check & 128 else 0)) & 255
    return check


def header(address, command):
    if type(address) != int or not 8 <= address < 120:
        raise ValueError('use a non-reserved 7-bit address')
    return bytes([address << 1, command, (address << 1) | 1])


def checked(address, command, data, received_pec, width):
    """Host verification. Call only after DONE and STOP with a fresh FIFO."""
    value = bytes(data)
    if len(value) != width or width not in (1, 2):
        raise ValueError('incorrect SMBus reply size')
    if pec(header(address, command) + value) != received_pec:
        raise ValueError('bad PEC')
    return int.from_bytes(value, 'little')


def volts(mode, word):
    """Host conversion for PMBus Linear16. Exponent is signed, mantissa is unsigned."""
    if not 0 <= mode <= 31 or not 0 <= word <= 65535:
        raise ValueError('need Linear16 mode and an unsigned 16-bit word')
    return word * 2.0**(mode if mode < 16 else mode-32)


def source(width, address=0x40, khz=100):
    # Receive the body in FIFO but keep the PEC in the final-result register.
    # In particular, the controller releases SCL without waiting on a host POP.
    if width not in (1, 2):
        raise ValueError('Read Byte or Read Word only')
    header(address, 0)
    template = block_source(width, address, khz)
    pre, tail = template.split('next_byte:\n', 1)
    _, tail = tail.split('# Final NACK:', 1)
    ending, extra = tail.split('ack_another:\n', 1)
    ack, bit = extra.split('JUMP next_byte\n', 1)
    calls = 'CALL receive_bit\n' * 8
    return (f'# SMBus {width} data byte(s) + PEC. DATA = command. CONFIG = 3.\n'
            + pre.replace('START; write_byte', 'START after write_byte')
            + 'next_byte:\n' + calls + 'RXPUT 512\n' + ack + 'LOOP next_byte\n'
            + '# The last byte is PEC. END exposes it on result page 0.\n'
            + calls + '# Final NACK:' + ending + bit)


def resident(address=0x40, khz=100):
    return link([('byte', source(1,address,khz)), ('word', source(2,address,khz))], isa='v6')


def read_vout(host, address=0x40, khz=100, polls=10000):
    """Read an already selected PMBus page using the project's CheckedHost."""
    img, windows = resident(address, khz)
    host.load(img, open_drain=3)
    def read(name, cmd, width):
        segment = windows[name]
        host.select(segment['first'], segment['last'], open_drain=3)
        host.start(cmd)
        checksum = host.finish(polls)
        data = [host.pop() for _ in range(width)]
        if None in data or host.pop() is not None:
            raise RuntimeError('incorrect payload length')
        return checked(address, cmd, data, checksum, width)
    mode = read('byte', VOUT_MODE, 1)
    if mode >= 32:
        raise ValueError('need Linear16 mode')
    return volts(mode, read('word', READ_VOUT, 2))
