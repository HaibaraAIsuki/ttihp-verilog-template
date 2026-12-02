"""Emit reproducible traces for both RTL and functional gate-level simulation."""
import argparse
from pathlib import Path
import random

from engine_model import Engine


class Stimulus:
    def __init__(self, file, seed, revision):
        self.file = file
        self.random = random.Random(seed)
        self.model = Engine(revision)
        self.edges = 0
        self.op_seen = set()

    def tick(self, cmd=0, arg=0, pins=None, rst_n=1, valid=1):
        pins = self.random.randrange(256) if pins is None else pins
        m = self.model
        if rst_n and (not valid or cmd in (0, 7)) and m.state == "running" and m.pc < len(m.image):
            self.op_seen.add(m.image[m.pc] >> 12)
        expected = m.tick(rst_n, valid, cmd, arg, pins)
        print(f"{rst_n:x} {valid:x} {cmd:x} {arg:04x} {pins:02x} {expected:07x}", file=self.file)
        self.edges += 1

    def load(self, program, od=0, data=0x5a, start=True):
        self.tick(1)
        for word in program:
            self.tick(2, word)
        self.tick(3, od)
        self.tick(4, data)
        if start:
            self.tick(5, len(program))

    def run(self, limit, pins=None):
        for _ in range(limit):
            if self.model.state != "running":
                break
            if self.random.getrandbits(1):
                self.tick(self.random.choice([0, 7]), pins=pins)
            else:
                self.tick(self.random.randrange(16), self.random.randrange(65536), pins=pins, valid=0)

    def directed(self):
        self.tick(rst_n=0)
        self.tick(rst_n=0)
        for delay in [0, 1, 2, 255, 511, 512, 4095]:
            self.load([0x1000 + delay, 0x2fff, 0])
            self.run(delay + 1)
            assert self.model.pc == 1 and self.model.state == "running"
            self.run(2)
            assert self.model.state == "done"
        for limit in [0, 1, 510, 511]:
            for success in [False, True]:
                self.load([0x3200 + limit, 0], start=False)
                # Bring a high level through the two-flop sampler on exactly
                # the final permitted observation. A miss faults at that edge.
                seq = [0] * limit + [int(success)] + [0, 0]
                self.tick(0, pins=seq[0])
                self.tick(5, 2, pins=seq[1])
                for pins in seq[2:]:
                    self.tick(7, pins=pins)
                self.run(1, pins=0)
                assert self.model.state == ("done" if success else "fault")
        for n in [1, 2, 7, 255]:
            self.load([0x6000 | n, 0x5000, 0x7001, 0])
            self.run(n * 2 + 2)
            assert self.model.state == "done"
        for target in [0, 62, 63]:
            for branch in [0x9000, 0xb000]:
                self.load([branch | target] + [0] * 62 + [0xc000])
                self.run(6)
        self.load([0x1000] * 64)
        self.run(65)
        assert self.model.state == "fault"
        self.load([0] * 64, start=False)
        self.tick(2, 0)
        assert self.model.state == "fault"
        for word in [0x0001, 0x4008, 0x5008, 0x6000, 0x6100, 0x7040, 0x7000,
                     0x8008, 0x9040, 0xa101, 0xb040, 0xb000, 0xc000, 0xc001,
                     0xd040, 0xe000, (0xf000 if self.model.revision == 3 else 0xffff)]:
            self.load([word])
            self.run(3)
            assert self.model.state == "fault"
        for cmd in range(16):
            self.load([0x2f5f, 0x9000], od=0b0110)
            self.tick(7)
            self.tick(cmd, self.random.randrange(65536))
            if cmd == 1:
                assert self.model.state == "idle"
            elif cmd == 8 and self.model.revision == 3 and self.model.state == "running":
                assert self.model.txq  # a valid concurrent push
            elif cmd in (0,7):
                assert self.model.state == "running"
            else:
                assert self.model.state == "fault"
        self.load([0x2f5f, 0x9000])
        self.tick()
        self.tick(7, rst_n=0)
        assert self.model.state == "idle"

        for length in [0, 1, 2, 63, 64]:
            for requested in [0, 1, 2, 63, 64, 65, 129, 256, 0xffff]:
                self.load([0] * length, start=False)
                self.tick(5, requested)
                assert (self.model.state == "running") == (requested == length and length > 0)
                self.tick(6)
                self.tick(5, length)
                assert self.model.state == "fault"
        for od in range(16):
            # Exercise every mask and both complementary output patterns. Drive,
            # release and shift from every lane at least once for each mode.
            words = []
            for mask in range(16):
                for value, enable in [(0b0101, 0b0110), (0b1010, 0b1001)]:
                    words += [0x2000 + (mask << 8) + (value << 4) + enable]
            for lane in range(4):
                words += [0x5000 + lane, 0x5004 + lane, 0x4000 + lane, 0x4004 + lane]
            self.load(words + [0], od, 0xcd)
            self.run(65)
            assert self.model.state == "done"
        if self.model.revision >= 2:
            for lane in range(4):
                for level in (0, 1):
                    for taken in (0, 1):
                        pin = (level if taken else 1 - level) << lane
                        self.load([0xd000 + (lane << 10) + (level << 9) + 3,
                                   0x2101, 0xe000, 0], start=False)
                        self.tick(0, pins=pin)
                        self.tick(5, 4, pins=pin)
                        self.run(4, pins=pin)
                        assert self.model.state == ("done" if taken else "fault")
            # Invalid destinations fail both ways, including on the final word.
            for bad in [0xd001, 0xd200 | 63, 0xd100]:
                self.load([bad])
                self.run(2)
                assert self.model.state == "fault"

    def streaming(self, trials):
        r = self.random
        for badcmd, badarg in [(9,0), (9,1), (8,256)]:
            self.load([0x9000])
            self.tick(badcmd, badarg)
            assert self.model.state == "fault"
        self.load([0x9000], start=False)
        self.tick(8, 0x55)
        self.tick(8, 0xaa)
        self.tick(8, 0xfe)
        assert self.model.state == "fault" and self.model.txq == [0x55, 0xaa]
        for bound in (0,1,2,254,511,1023,2046,2047):
            for match in (False,True):
                # No empty bypass. A push made on the previous edge can
                # satisfy the *last* permitted TXGET attempt.
                self.load([0xf000 + bound, 0x5000, 0], start=False)
                if match and bound == 0:
                    self.tick(8, 0xa5)
                self.tick(5,3)
                if bound == 2047:
                    self.run(3000)
                    assert self.model.state == "running"
                    self.tick(8 if match else 6, 0xa5)
                elif bound:
                    self.run(bound - 1)
                    self.tick(8 if match else 0, 0xa5)
                self.run(4)
                assert self.model.state == ("done" if match else "fault")
        self.load([0xffff, 0xffff, 0xffff, 0], start=False)
        self.tick(5, 4)
        self.run(32)
        assert self.model.state == "running" and len(self.model.rxq) == 2
        self.tick(9)
        assert self.model.pc == 2 and len(self.model.rxq) == 1
        self.run(2)
        assert self.model.state == "done" and len(self.model.rxq) == 2
        self.tick(9); self.tick(9)
        assert self.model.state == "done" and not self.model.rxq
        for _ in range(trials):
            words = [0xf7ff, 0x5000, 0x4000, 0xf800 + r.choice([0,3,2047]), 0x9000]
            self.load(words)
            queued = 0
            for _ in range(r.randrange(10,90)):
                if self.model.state == "fault":
                    break
                if len(self.model.txq) < 2 and r.randrange(3) == 0:
                    self.tick(8, r.randrange(256))
                    queued += 1
                elif self.model.rxq and r.randrange(3) == 0:
                    self.tick(9)
                elif r.randrange(100) == 0:
                    self.tick(0, rst_n=0)
                    break
                else:
                    self.tick(7)
            self.tick(6)
        self.tick(1)

    def random_programs(self, trials):
        r = self.random
        for _ in range(trials):
            length = r.randint(2,64)
            program = []
            for _ in range(length - 1):
                lane = r.randrange(8)
                word = r.choice([0x1000 + r.randrange(10), 0x2000 + r.randrange(4096),
                                 0x4000 + lane, 0x5000 + lane, 0x6000 + r.randrange(1,9),
                                 0x7000 + r.randrange(length), 0x8000 + lane, 0xa100,
                                 0xa000 + r.randrange(256), 0xb000 + r.randrange(length),
                                 0xc000, 0x3000 + r.randrange(8)*512 + r.randrange(5)])
                program.append(word)
            if self.model.revision >= 2 and r.randrange(3) == 0:
                idx = r.randrange(length - 1)
                program[idx] = 0xd000 + (r.randrange(8) << 9) + r.randrange(length)
            self.load(program + [0], r.randrange(16), r.randrange(256))
            self.run(160)
            self.tick(5, length)  # rejected after fault or while already running
            self.run(80)
            # Straight-line and bounded-loop paths explore longer legal sequences.
            actions = [r.choice([0x2000 + r.randrange(4096), 0x4000 + r.randrange(8),
                                 0x5000 + r.randrange(8), 0xa000 + r.randrange(256),
                                 0xa100, 0x1000 + r.randrange(5)]) for _ in range(r.randrange(1, 10))]
            n = r.randrange(1, 10)
            self.load([0x6000 + n] + actions + [0x7001, 0], r.randrange(16), r.randrange(256))
            self.run(1024)
            assert self.model.state == "done"
            if r.randrange(5) == 0:
                self.tick(4, r.randrange(256))
                self.tick(3, r.randrange(16))
                self.tick(5, len(self.model.image))
                self.run(1024)
                assert self.model.state == "done"
        self.tick(1)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    p.add_argument("--seed", type=int, default=1203)
    p.add_argument("--trials", type=int, default=300)
    p.add_argument("--revision", type=int, choices=(1,2,3), default=1)
    args = p.parse_args()
    with args.output.open("w") as f:
        stimulus = Stimulus(f, args.seed, args.revision)
        stimulus.directed()
        stimulus.random_programs(args.trials)
        if args.revision == 3:
            stimulus.streaming(args.trials)
        assert stimulus.op_seen == set(range(16))
        print(f"revision={args.revision} seed={args.seed} trials={args.trials} edges={stimulus.edges} all opcode nibbles exercised")


if __name__ == "__main__":
    main()
