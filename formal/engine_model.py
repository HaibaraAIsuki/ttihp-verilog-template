"""Cycle reference for the PPE-1 command interface and 16-bit ISA.

A tick observes pins sampled two edges earlier. A wait instruction consumes a
finite observation budget. Memory is a list of completely received words.
"""

class Engine:
    def __init__(self, revision=1):
        assert revision in (1, 2, 3)
        self.revision = revision
        self.samples = [0, 0]
        self.clear()

    def clear(self):
        self.txq, self.rxq = [], []
        self.image = []
        self.state = "idle"
        self.od = 15
        self.staged = 0
        self.result = 0
        self.out = self.oe = 0
        self.start_context()

    def start_context(self):
        self.pc = 0
        self.tx = self.staged
        self.rx = 0
        self.count = 0
        self.link = None
        self.remaining = None

    def fail(self):
        self.state = "fault"
        self.out = self.oe = 0

    def command(self, cmd, arg):
        if self.state == "running":
            self.fail()
        elif cmd == 2 and len(self.image) < 64:
            self.image.append(arg)
            self.state = "idle"
        elif cmd == 3:
            self.od = arg & 15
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
        if self.pc >= len(self.image):
            self.fail()
            return
        word = self.image[self.pc]
        op, arg = divmod(word, 4096)
        nxt = self.pc + 1
        lane = arg & 3
        direction = bool(arg & 4)
        bit = (sample >> lane) & 1
        if op == 0 and arg == 0:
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
        elif op == 7 and arg < len(self.image) and self.count:
            self.count -= 1
            if self.count:
                nxt = arg
        elif op == 8 and arg < 8 and bit == direction:
            pass
        elif op == 9 and arg < len(self.image):
            nxt = arg
        elif op == 10 and arg <= 256:
            self.tx = self.staged if arg == 256 else arg
        elif op == 11 and arg < len(self.image) and self.link is None and nxt < len(self.image):
            self.link, nxt = nxt, arg
        elif op == 12 and arg == 0 and self.link is not None:
            nxt, self.link = self.link, None
        elif op == 13 and self.revision >= 2 and not arg & 0x1c0 and (arg & 63) < len(self.image):
            if (sample >> (arg >> 10)) & 1 == (arg >> 9) & 1:
                nxt = arg & 63
        elif op == 15 and self.revision == 3:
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
        sample = self.samples.pop(0)
        self.samples.append(pins & 15)
        if not rst_n or valid and cmd == 1:
            self.clear()
        elif self.state != "fault":
            if self.revision == 3 and valid and cmd in (8, 9):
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
        flags = {"fault": 4, "done": 2, "running": 1, "idle": 0}[self.state]
        fifo_pins = 0
        if self.revision == 3:
            occupancy = ((len(self.txq) << 4) | (len(self.rxq) << 2) |
                         (int(len(self.txq) < 2) << 1) | int(bool(self.rxq)))
            head = self.rxq[0] if self.rxq else 0
            fifo_pins = (occupancy << 35) | (head << 27)
        return fifo_pins | (flags << 24) | (self.result << 16) | (self.oe << 8) | self.out
