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
        if not 1 <= len(image) <= 64 or any(not 0 <= w <= 0xffff for w in image):
            raise ValueError("image must contain 1..64 unsigned 16-bit words")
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


def read_hex(path):
    with open(path) as f:
        return [int(line.strip(), 16) for line in f if line.strip()]
