# SPDX-License-Identifier: Apache-2.0
"""Independent fixture arithmetic, polynomial long division instead of an LFSR."""
def remainder(packet):
    dividend = int.from_bytes(packet, 'big') << 8
    while dividend.bit_length() > 8:
        dividend ^= 0x107 << (dividend.bit_length()-9)
    return dividend


def response(addr, cmd, width, value, fault):
    payload = value.to_bytes(width, 'little')
    check = remainder(bytes([2*addr, cmd, 2*addr+1]) + payload)
    if fault == 'pec':
        check ^= 0x80
    if fault == 'data':
        payload = bytes([payload[0]^1]) + payload[1:]
    return payload + bytes([check])
