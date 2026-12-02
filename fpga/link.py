"""Board-side instrumentation access. Only the host scan path uses this transport."""
import fcntl
import os
import struct
import tempfile
import sys
import time
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "experiments/receiver"))
from jtag import Link


class LabLink(Link):
    def __init__(self):
        path = Path(tempfile.gettempdir()) / f"ppe-acz702-jtag-{os.getuid()}.lock"
        self.lock_file = path.open("a")
        # Serialize test sessions, including reconfiguration and post-run reset.
        fcntl.flock(self.lock_file, fcntl.LOCK_EX)
        try:
            super().__init__()
        except Exception:
            self.lock_file.close()
            raise

    def close(self):
        try:
            super().close()
        finally:
            self.lock_file.close()

    def words(self, values):
        """Pack multiple documented USER1 scans in one FTDI write; TCK is 1 MHz."""
        values = list(values)
        ans = []
        for offset in range(0, len(values), 90):
            part = values[offset:offset + 90]
            # RTI -> Select DR -> Capture DR -> Shift DR; shift 32 data bits.
            # Final shifting edge clocks ARM DAP BYPASS. Return to RTI via UPDATE.
            cmd = b"".join(b"\x4b\x02\x01\x3d\x03\x00" + struct.pack("<I", v)
                           + b"\x4b\x02\x03" for v in part) + b"\x87"
            self.send(cmd)
            ans.extend(struct.unpack("<" + "I" * len(part), self.read(4*len(part))))
        return ans


@dataclass(frozen=True)
class Row:
    t: int
    raw: int

    @property
    def status(self): return self.raw >> 20
    @property
    def val(self): return self.raw >> 16 & 15
    @property
    def peer(self): return self.raw >> 12 & 15
    @property
    def pval(self): return self.raw >> 8 & 15
    @property
    def pins(self): return self.raw >> 4 & 15
    @property
    def oe(self): return self.raw & 15


class Board:
    def __init__(self, link):
        self.link = link
        self.words = link.words
        self.words([0x10000000])
        assert self.page(0) == 0x50504532, "unexpected fixture signature"
        assert self.status() == (0xa0, 0), "reset failed"
        self.image = None

    def page(self, n):
        return self.words([0x80000000 | n, 0])[1]

    def status(self):
        v = self.page(1)
        assert v >> 16 == 0xc5a1, hex(v)
        return (v >> 8) & 255, v & 255

    @staticmethod
    def frame(cmd, arg=0): return 0x20000000 | (cmd << 16) | arg

    def load(self, words, od=0):
        self.words([self.frame(1), self.frame(3, od)]
                   + [self.frame(2, w) for w in words])
        self.image = tuple(words), od
        assert self.status() == (0xa0, 0), "program load did not leave idle"

    def peer(self, code, init=(0,0,15)):
        assert len(code) <= 128, len(code)
        drive, val, pull = init
        self.words([0x40000000 | (drive << 8) | (val << 4) | pull]
                   + [0x30000000 | w for w in code])

    def begin(self, data, disturbance=(0,0)):

        action, delay = disturbance
        self.words([self.frame(4, data), 0x60000000 | action<<20 | delay,
                    self.frame(5, len(self.image[0]))])
    def run(self, data, disturbance=(0,0), wait=.004, record=True):
        self.begin(data,disturbance)
        time.sleep(wait)
        return self.finish(record)

    def finish(self,record=True):
        self.words([0xb0000000])
        status, result = self.status()
        flags = self.page(2)
        count = flags & 1023
        assert not flags & ((1 << 18) | (1 << 16) | (1 << 15) | (1 << 12)), hex(flags)
        assert 0 < count <= 512, count
        rows = []
        if record:
            cmds = [0x90000000 | (hi << 9) | row for row in range(count) for hi in [0,1]]
            values = self.words(cmds+[0])[1:]
            rows = [Row(*values[i:i+2]) for i in range(0, len(values), 2)]
            assert rows[0].t == 0 and all(a.t < b.t for a,b in zip(rows,rows[1:])), rows
            assert rows[-1].oe == 0, rows[-1]
        return status, result, flags, rows
