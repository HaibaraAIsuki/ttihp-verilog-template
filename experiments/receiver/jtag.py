"""ACZ702 USER1 test link and volatile PL configuration via libftdi1."""
import ctypes as c
from pathlib import Path
import struct
import time


class Link:
    def __init__(self):
        adapters = []
        for device in Path("/sys/bus/usb/devices").glob("*/idVendor"):
            base = device.parent
            if (device.read_text().strip() == "0403"
                    and (base / "idProduct").read_text().strip() == "6014"
                    and (base / "manufacturer").read_text().strip() == "Digilent"):
                adapters.append((base / "serial").read_bytes().strip())
        if len(adapters) != 1:
            raise RuntimeError("Connect exactly one Digilent FT232H adapter")
        self.lib = c.CDLL("libftdi1.so.2")
        self.lib.ftdi_new.restype = c.c_void_p
        self.ctx = c.c_void_p(self.lib.ftdi_new())
        if not self.ctx:
            raise MemoryError()
        self.call("usb_open_desc", 0x403, 0x6014, None, adapters[0])
        self.call("set_bitmode", 0, 0)
        self.call("set_latency_timer", 2)
        self.call("set_bitmode", 11, 2)
        time.sleep(0.06)
        self.send(bytes.fromhex("8a 86 1d 00 80 08 0b 85 87"))
        self.call("read_data", c.create_string_buffer(128), 128)
        self.tms(5, 31)
        self.tms(4, 2)
        ids = struct.unpack("<II", self.exchange(bytes(8)))
        self.exit_scan()
        if ids[0] & 0x0fffffff != 0x03722093 or ids[1] != 0x4ba00477:
            raise RuntimeError(f"Unexpected JTAG chain {ids}")
        print(f"PL {ids[0]:08x} DAP {ids[1]:08x}")

    def call(self, name, *args):
        value = getattr(self.lib, "ftdi_" + name)(self.ctx, *args)
        if value < 0:
            raise RuntimeError(f"libftdi {name} returned {value}")
        return value

    def close(self):
        time.sleep(0.01)
        self.call("set_bitmode", 0, 0)
        self.call("usb_close")
        self.lib.ftdi_free(self.ctx)

    def send(self, data):
        if self.call("write_data", data, len(data)) != len(data):
            raise IOError("Short USB write")

    def read(self, size):
        buf = c.create_string_buffer(size)
        offset = 0
        deadline = time.monotonic() + 3
        while offset < size:
            if time.monotonic() > deadline:
                raise TimeoutError(f"USB returned {offset}/{size} bytes")
            offset += self.call("read_data", c.byref(buf, offset), size - offset)
        return buf.raw

    def tms(self, count, pattern):
        self.send(bytes((0x4b, count-1, pattern, 0x87)))
        time.sleep(0.002)

    def exit_scan(self, last=0):
        self.tms(3, 3 | (last << 7))  # one final data bit, update, idle

    def exchange(self, data):
        self.send(b"\x3d" + struct.pack("<H", len(data)-1) + data + b"\x87")
        return self.read(len(data))

    def ir(self, opcode):
        self.tms(4, 3)
        status = self.exchange(bytes((opcode | 0xc0,)))[0]
        self.tms(1, 0x80)
        self.exit_scan(1)  # ARM instruction is four BYPASS bits
        return status & 63

    def word(self, command):
        self.tms(3, 1)
        response = self.exchange(struct.pack("<I", command))
        self.exit_scan()  # extra bit clocks the DAP bypass register
        return int.from_bytes(response, "little")

    def configure(self, filename):
        raw = Path(filename).read_bytes()
        pos = 13
        fields = {}
        for tag in b"abcde":
            if raw[pos] != tag:
                raise ValueError("Invalid .bit header")
            size = 4 if tag == ord("e") else 2
            length = int.from_bytes(raw[pos+1:pos+1+size], "big")
            pos += 1 + size
            fields[chr(tag)] = raw[pos:pos+length]
            pos += length
        if pos != len(raw) or fields["b"] != b"xc7z010clg400-1\0":
            raise ValueError("Wrong device or truncated .bit file")
        reverse = bytes(int(f"{i:08b}"[::-1], 2) for i in range(256))
        data = fields["e"].translate(reverse)
        self.ir(0x0b)  # JPROGRAM
        time.sleep(0.1)
        for _ in range(40):
            if self.ir(63) & 16:
                break
            time.sleep(0.05)
        else:
            raise RuntimeError("INIT_B low")
        self.ir(5)  # CFG_IN
        self.tms(3, 1)
        for i in range(0, len(data), 2048):
            self.exchange(data[i:i+2048])
        self.exit_scan()
        self.ir(12)  # JSTART
        self.exchange(bytes(256))
        status = self.ir(63)
        if not status & 32:
            raise RuntimeError(f"DONE low: IR={status:02x}")
        print("PL configuration DONE")
