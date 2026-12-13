"""Small C ABI to the verilated production engine, with no internal signal access."""
import ctypes
from pathlib import Path


class Engine:
    def __init__(self, library):
        self.lib = ctypes.CDLL(str(Path(library).resolve()))
        ptr, uint = ctypes.c_void_p, ctypes.c_uint
        self.lib.sim_new.restype = ptr
        for name, args, result in [
                ("sim_close", [], None), ("sim_command", [uint, uint], None),
                ("sim_reset", [], None), ("sim_state", [], uint),
                ("sim_fifo", [], uint), ("sim_time", [], ctypes.c_uint64), ("sim_set", [uint], None),
                ("sim_step", [uint, ctypes.c_bool], None)]:
            fn = getattr(self.lib, name)
            fn.argtypes = [ptr] + args
            fn.restype = result
        self.sim = self.lib.sim_new()

    def close(self):
        self.lib.sim_close(self.sim)

    def cmd(self, command, arg=0):
        self.lib.sim_command(self.sim, command, arg)

    def reset(self):
        self.lib.sim_reset(self.sim)

    def step(self, cycles=1, watch=False):
        if cycles < 0:
            raise ValueError(cycles)
        self.lib.sim_step(self.sim, cycles, watch)
        return self.state

    @property
    def time(self):
        return self.lib.sim_time(self.sim)

    @property
    def fifo(self):
        return self.lib.sim_fifo(self.sim)

    @property
    def state(self):
        return self.lib.sim_state(self.sim)

    def pins(self, levels):
        self.lib.sim_set(self.sim, levels)

    def load(self, words, od=0):
        self.cmd(1)
        for insn in words:
            self.cmd(2, insn)
        self.cmd(3, od)
        self.length = len(words)

    def start(self, data=0):
        self.cmd(4, data)
        self.cmd(5, self.length)

    def run_end(self, bound=200000):
        # Pin transitions can occur before the terminal state.
        end = self.time + bound
        while self.state >> 24 == 1 and self.time < end:
            self.step(min(200000, end-self.time), watch=True)
        return self.state


def check_terminal(state, expected=0, fault=False, *, require_zero_shadow=False):
    if fault:
        assert state >> 24 == 4, f"expected fault, got {state:07x}"
    else:
        assert state >> 24 == 2, f"expected done, got {state:07x}"
        assert (state >> 16) & 255 == expected, f"got {(state >> 16)&255:02x}, expected {expected:02x}"
    assert not (state & 0xff00), f"pins still driven at stop {state:07x}"
    if require_zero_shadow:
        assert not (state & 255), f"nonzero high-impedance output shadow {state:07x}"
