# SPDX-License-Identifier: Apache-2.0
"""One MCTP Control Get Endpoint ID request in an SMBus Block Write."""
from tools.programs import i2c_source
from tools.resident import link


def pec(data):
    """CRC-8/SMBUS on all preceding octets, including the address and W bit."""
    crc = 0
    for octet in bytes(data):
        crc ^= octet
        for _ in range(8):
            crc = ((crc << 1) ^ (7 if crc & 0x80 else 0)) & 0xff
    return crc


def request(dst=0x30, src=0x20, deid=9, seid=8, tag=0, instance=0):
    """This example uses two different, already addressed unicast endpoints."""
    for name, number, first, last in (
        ("dst", dst, 8, 119), ("src", src, 8, 119), ("deid", deid, 8, 254),
        ("seid", seid, 8, 254), ("tag", tag, 0, 7), ("instance", instance, 0, 31)
    ):
        if type(number) is not int or not first <= number <= last:
            raise ValueError(name)
    if src == dst or deid == seid:
        raise ValueError("two distinct endpoints required")
    header = bytes([1, deid, seid, 0xc8 | tag])  # SOM, EOM, seq 0, TO=1
    ctrl = bytes([0, 0x80 | instance, 2])       # no IC, request, no datagram
    body = bytes([src << 1 | 1]) + header + ctrl
    raw = bytes([dst << 1, 15, len(body)]) + body
    return raw + bytes([pec(raw)])


def source(packet, khz=100):
    """Expand the V6 checked-STOP write program. Packet includes its PEC.

    Raw packets are accepted so that a fixture can deliberately corrupt PEC.
    """
    if len(packet) != 12 or packet[0] & 1:
        raise ValueError("expected 12 wire octets beginning with address + W")
    base = i2c_source(False, packet[0] >> 1, khz)
    if base.count("TXRELOAD\nCALL write_byte\n") != 1:
        raise ValueError("unsupported base program")
    seq = "".join(f"TXIMM {value}\nCALL write_byte\n" for value in packet[1:])
    return base.replace("TXRELOAD\nCALL write_byte\n", seq)


def image(packet, khz=100):
    return link([("get_eid", source(packet, khz))], isa="v6")[0]


if __name__ == "__main__":
    print(source(request()), end="")
