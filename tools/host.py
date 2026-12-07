# SPDX-License-Identifier: Apache-2.0
"""PPE-1 host-side loader. Pure Python suitable for a microcontroller port.

The adapter writes the whole dedicated input bus, reads the whole output bus
and waits at least four active PPE clocks between changes. Drive none of the
four bidirectional protocol lanes from the host. System clock runs separately.
"""

IDLE, RUNNING, DONE, FAULT = 0xa0, 0xa1, 0xa2, 0xa4


def frame_levels(command, argument=0, page=1):
    """Yield ui_in bus values for a complete 24-bit MSB-first host frame."""
    if not (0 <= command < 16 and 0 <= argument < 65536 and 0 <= page < 4):
        raise ValueError("host field outside encoded width")
    select = page << 3
    yield select | 1
    yield select
    word = (command << 16) | argument
    for i in range(23, -1, -1):
        data = select | (((word >> i) & 1) << 2)
        yield data
        yield data | 2
    yield select
    yield select | 1


class Host:
    capacity = 64

    def __init__(self, write_ui, read_uo, wait_half):
        self.write_ui, self.read_uo, self.wait_half = write_ui, read_uo, wait_half
        self.length = 0

    def _send(self, command, argument=0):
        for value in frame_levels(command, argument):
            self.write_ui(value)
            self.wait_half()
        # Allow the commit and status update before a following host read.
        self.wait_half()

    def page(self, number):
        if not 0 <= number <= 3:
            raise ValueError("read page outside 0..3")
        self.write_ui(1 | (number << 3))
        self.wait_half()
        return int(self.read_uo()) & 255

    def status(self):
        return self.page(1)

    def clear(self):
        self.length = 0
        self._send(1)
        if self.status() != IDLE:
            raise RuntimeError("CLEAR did not reach idle; check reset and selection")

    def load(self, words, open_drain=0):
        image = tuple(words)
        if not 1 <= len(image) <= self.capacity or any(not 0 <= w <= 0xffff for w in image):
            raise ValueError("invalid image length or 16-bit word")
        if not 0 <= open_drain <= 15:
            raise ValueError("open-drain mask outside the four lanes")
        self.clear()
        for w in image:
            self._send(2, w)
        self._send(3, open_drain)
        if self.status() != IDLE:
            raise RuntimeError("device rejected image")
        self.length = len(image)

    def start(self, payload=0):
        if not self.length or not 0 <= payload <= 255:
            raise ValueError("load an image and supply an unsigned byte")
        if self.status() not in (IDLE, DONE):
            raise RuntimeError("device is busy or faulted")
        self._send(4, payload)
        self._send(5, self.length)

    def finish(self, polls):
        """Poll budget is in adapter reads. On timeout, abort and release outputs."""
        if polls <= 0:
            raise ValueError("poll budget must be positive")
        for _ in range(polls):
            status = self.status()
            if status == DONE:
                return self.page(0)
            if status != RUNNING:
                raise RuntimeError("device stopped with status %02x" % status)
        self.abort()
        raise RuntimeError("host deadline expired; transaction aborted")

    def abort(self):
        self._send(6)


    def push(self, byte):
        if not 0 <= byte <= 255:
            raise ValueError("expected an unsigned byte")
        if self.status() == FAULT or not self.page(2) & 2:
            return False
        self._send(8, byte)
        if self.status() == FAULT:
            raise RuntimeError("fault during transmit push")
        return True

    def pop(self):
        if self.status() == FAULT:
            raise RuntimeError("faulted device")
        if not self.page(2) & 1:
            return None
        value = self.page(3)
        self._send(9)
        if self.status() == FAULT:
            raise RuntimeError("fault during receive pop")
        return value


class ResidentHost(Host):
    """V4b protocol only. Select the correct driver for your programmed board."""
    capacity = 256

    def select(self, first, last, open_drain=0):
        if not (0 <= first <= last < self.length and 0 <= open_drain <= 15):
            raise ValueError("invalid window or open-drain mask")
        if self.status() not in (IDLE,DONE):
            raise RuntimeError("park or finish the old program first")
        self._send(10, (last << 8) | first)
        self._send(3, open_drain)
        if self.status() != IDLE:
            raise RuntimeError("window selection failed")

    def park(self):
        """Immediately release all pins and flush queues. A bus may need recovery."""
        self._send(11)
        if self.status() != IDLE:
            raise RuntimeError("PARK failed")

    def request_stop(self):
        """Ask the running program to stop at CHECKPOINT. It may never reach one."""
        status = self.status()
        if status in (IDLE, DONE):
            return
        if status != RUNNING:
            raise RuntimeError("faulted device")
        self._send(12)

    def pop(self):
        """V4b allows draining previously received bytes after a later fault."""
        if not self.page(2) & 1:
            return None
        value = self.page(3)
        self._send(9)
        return value


def read_hex(path):
    with open(path) as f:
        return [int(line.strip(), 16) for line in f if line.strip()]


def image_crc(words):
    crc = 65535
    for w in words:
        if not 0 <= w <= 65535:
            raise ValueError("expected a 16-bit instruction")
        for byte in (w >> 8, w & 255):
            crc ^= byte << 8
            for _ in range(8):
                crc = ((crc << 1) ^ (0x1021 if crc & 0x8000 else 0)) & 0xffff
    return crc


class CheckedHost(ResidentHost):
    """V4c resident images use an optional upload seal, enabled by this driver."""
    def load(self, words, open_drain=0, seal=True):
        image = tuple(words)
        super().load(image, open_drain)
        if seal:
            self._send(13, image_crc(image))
            if self.status() == FAULT or not self.page(2) & 128:
                self.length = 0
                raise RuntimeError("image checksum rejected; reload required")

    def select(self, first, last, open_drain=0, qualify=0):
        if not 0 <= qualify <= 15:
            raise ValueError("input filter mask outside four lanes")
        super().select(first, last, open_drain)
        if qualify:
            self._send(3, (qualify << 4) | open_drain)
            if self.status() != IDLE:
                raise RuntimeError("CONFIG rejected")
