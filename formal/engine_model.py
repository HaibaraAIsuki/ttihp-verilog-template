"""Cycle reference for the PPE-1 command interface and 16-bit ISA.

A tick observes pins sampled two edges earlier. A wait instruction consumes a
finite observation budget. Memory is a list of completely received words.
"""

from binascii import crc_hqx


class Engine:
    def __init__(self, revision=1):
        assert revision in (1, 2, 3, 4, 5, 6, 7, 8)
        self.revision = revision
        self.samples = [0, 0]
        self.clear()

    def clear(self):
        self.image = []
        self.sealed = False
        self.base, self.last = 0, 255 if self.revision >= 4 else 63
        self.clear_context()

    def clear_context(self):
        self.txq, self.rxq = [], []
        self.stop_requested = False
        self.filter_mask = self.filter_held = 0
        self.filter_samples = [0,0,0]
        self.state = "idle"
        self.od = 15
        self.staged = 0
        self.result = 0
        self.out = self.oe = 0
        self.start_context()

    def start_context(self):
        self.pc = self.base
        self.tx = self.staged
        self.rx = 0
        self.count = 0
        self.link = None
        self.remaining = None

    def fail(self):
        self.stop_requested = False
        self.state = "fault"
        self.out = self.oe = 0

    def command(self, cmd, arg):
        if self.state == "running":
            self.fail()
        elif cmd == 2 and not self.sealed and len(self.image) < (256 if self.revision >= 4 else 64):
            self.image.append(arg)
            self.state = "idle"
        elif cmd == 10 and self.revision >= 4 and (arg & 255) <= (arg >> 8) < len(self.image):
            self.base, self.last = arg & 255, arg >> 8
            if self.revision >= 5:
                self.clear_context()
        elif cmd == 13 and self.revision >= 6:
            reference = crc_hqx(b"".join(word.to_bytes(2,"big") for word in self.image), 65535)
            if self.image and reference == arg:
                self.sealed = True
            else:
                self.base, self.last = 0, 255
                self.image, self.link, self.sealed = [], None, False
                self.fail()
        elif cmd == 12 and arg == 0 and self.revision >= 6:
            pass
        elif cmd == 3:
            self.od = arg & 15
            if self.revision >= 6:
                self.filter_mask = (arg >> 4) & 15
        elif cmd == 4:
            self.staged = arg & 255
        elif cmd == 5 and 0 < arg == len(self.image):
            self.start_context()
            self.state = "running"
        else:
            self.fail()

    def drive(self, lane, value, enable):
        bit = 1 << lane
        released_high = bool(self.od & bit) and value
        self.oe = (self.oe & ~bit) | (int(enable and not released_high) << lane)
        self.out = (self.out & ~bit) | (int(value and not released_high) << lane)

    def retire(self, sample):
        if not self.base <= self.pc <= min(self.last, len(self.image) - 1):
            self.fail()
            return
        word = self.image[self.pc]
        op, arg = divmod(word, 4096)
        nxt = self.pc + 1
        lane = arg & 3
        direction = bool(arg & 4)
        bit = (sample >> lane) & 1
        max_pc = min(self.last, len(self.image) - 1)
        target_mask = 255 if self.revision >= 4 else 63
        if (op == 0 and arg == 0) or (op == 14 and arg == 1 and self.revision >= 5 and self.stop_requested):
            self.stop_requested = False
            self.state = "done"
            self.out = self.oe = 0
            self.result = self.rx
        elif op == 1 or op == 3:
            budget = arg + 1 if op == 1 else (arg & 511) + 1
            if self.remaining is None:
                self.remaining = budget
            self.remaining -= 1
            matched = op == 3 and ((sample >> (arg >> 10)) ^ (arg >> 9)) & 1 == 0
            if not matched and self.remaining:
                return
            if op == 3 and not matched:
                self.fail()
        elif op == 2:
            for index in range(4):
                if arg & (1 << (8 + index)):
                    self.drive(index, (arg >> (4 + index)) & 1, (arg >> index) & 1)
        elif op == 4 and arg < 8:
            self.rx = ((self.rx * 2 + bit) & 255) if direction else (self.rx // 2 + bit * 128)
        elif op == 5 and arg < 8:
            value = self.tx >> 7 if direction else self.tx & 1
            self.drive(lane, value, True)
            self.tx = ((self.tx * 2) & 255) if direction else self.tx // 2
        elif op == 6 and 0 < arg < 256:
            self.count = arg
        elif op == 7 and self.base <= arg <= max_pc and self.count:
            self.count -= 1
            if self.count:
                nxt = arg
        elif op == 8 and arg < 8 and bit == direction:
            pass
        elif op == 9 and self.base <= arg <= max_pc:
            nxt = arg
        elif op == 10 and arg <= 256:
            self.tx = self.staged if arg == 256 else arg
        elif op == 10 and arg == 257 and self.revision >= 8:
            self.tx = self.rx
        elif op == 11 and self.base <= arg <= max_pc and self.link is None and nxt <= max_pc:
            self.link, nxt = nxt, arg
        elif op == 12 and arg == 0 and self.link is not None:
            nxt, self.link = self.link, None
        elif op == 13 and self.revision >= 2 and not arg & (0x1ff ^ target_mask) and self.base <= (arg & target_mask) <= max_pc:
            if (sample >> (arg >> 10)) & 1 == (arg >> 9) & 1:
                nxt = arg & target_mask
        elif op == 14 and arg == 1 and self.revision >= 5:
            pass
        elif op == 15 and self.revision >= 3:
            put = bool(arg & 2048)
            budget = arg & 2047
            if put and len(self.rxq) < 2:
                self.rxq.append(self.rx)
            elif not put and self.txq:
                self.tx = self.txq.pop(0)
            elif budget == 2047:
                return
            else:
                if self.remaining is None:
                    self.remaining = budget + 1
                self.remaining -= 1
                if self.remaining:
                    return
                self.fail()
        else:
            # Revision 2 also defines E000 as an explicit failure.
            self.fail()
        self.pc = nxt
        self.remaining = None

    def tick(self, rst_n, valid, cmd, arg, pins):
        prev_oe, prev_out, prev_state = self.oe, self.out, self.state
        sample = self.samples.pop(0)
        self.samples.append(pins & 15)
        if self.revision >= 6:
            recent = self.filter_samples + [sample]
            for lane in range(4):
                observations = [(x >> lane) & 1 for x in recent]
                if all(observations):
                    self.filter_held |= 1 << lane
                if not any(observations):
                    self.filter_held &= ~(1 << lane)
            self.filter_samples = recent[1:]
            sample = (sample & ~self.filter_mask) | (self.filter_held & self.filter_mask)
        if not rst_n or valid and cmd == 1:
            self.clear()
        elif self.revision >= 5 and valid and cmd == 11 and arg == 0:
            self.clear_context()
        elif self.state == "fault" and self.revision >= 5 and valid and cmd == 9 and arg == 0 and self.rxq:
            self.rxq.pop(0)
        elif self.state != "fault":
            if self.revision >= 5 and valid and cmd == 12 and arg == 0 and self.state == "running":
                self.stop_requested = True
                self.retire(sample)
            elif self.revision >= 3 and valid and cmd in (8, 9):
                # Decide acceptance from the pre-edge state. Retire first so a
                # push into an empty FIFO never bypasses into the shift register.
                push_ok = cmd == 8 and arg < 256 and len(self.txq) < 2
                pop_ok = cmd == 9 and arg == 0 and self.rxq
                if push_ok or pop_ok:
                    if self.state == "running":
                        self.retire(sample)
                    if push_ok:
                        self.txq.append(arg)
                    else:
                        self.rxq.pop(0)
                else:
                    self.fail()
            elif valid and cmd not in (0, 7):
                self.command(cmd, arg)
            elif self.state == "running":
                self.retire(sample)
        if self.revision >= 7:
            if prev_state != "running":
                self.out = 0
            released = (prev_oe & ~self.oe) if rst_n else 0
            self.out = (self.out & ~released) | (prev_out & released)
        flags = {"fault": 4, "done": 2, "running": 1, "idle": 0}[self.state]
        fifo_pins = 0
        if self.revision >= 3:
            ready = len(self.txq) < 2 and (self.revision < 5 or self.state != "fault")
            occupancy = ((len(self.txq) << 4) | (len(self.rxq) << 2) |
                         (int(ready) << 1) | int(bool(self.rxq)) |
                         (int(self.stop_requested) << 6) | (int(self.sealed) << 7))
            head = self.rxq[0] if self.rxq else 0
            fifo_pins = (occupancy << 35) | (head << 27)
        return fifo_pins | (flags << 24) | (self.result << 16) | (self.oe << 8) | self.out
