// Verilator bridge for clocked pin-level tests. Only public RTL ports are used.
#include <cstdint>
#include "Vppe_engine.h"

struct Simulator {
    Vppe_engine dut;
    std::uint64_t cycles = 0;
    unsigned peer_levels = 0xff;

    Simulator() {
        dut.clk = 0;
        dut.rst_n = 0;
        dut.cmd_valid = 0;
        dut.cmd = 0;
        dut.arg = 0;
        tick();
        dut.rst_n = 1;
    }
    unsigned state() const {
        return dut.pin_out | (static_cast<unsigned>(dut.pin_oe) << 8)
               | (static_cast<unsigned>(dut.result) << 16)
               | (static_cast<unsigned>(dut.running) << 24)
               | (static_cast<unsigned>(dut.done) << 25)
               | (static_cast<unsigned>(dut.fault) << 26);
    }
    void tick() {
        dut.pin_in = (dut.pin_out | ~dut.pin_oe) & peer_levels;
        dut.clk = 0;
        dut.eval();
        dut.clk = 1;
        dut.eval();
        ++cycles;
    }
};

extern "C" {
Simulator *sim_new() { return new Simulator; }
void sim_close(Simulator *s) { s->dut.final(); delete s; }
void sim_command(Simulator *s, unsigned cmd, unsigned arg) {
    s->dut.cmd_valid = 1;
    s->dut.cmd = cmd;
    s->dut.arg = arg;
    s->tick();
    s->dut.cmd_valid = 0;
}
void sim_reset(Simulator *s) {
    s->dut.rst_n = 0;
    s->tick();
    s->dut.rst_n = 1;
}
unsigned sim_state(Simulator *s) { return s->state(); }
unsigned sim_fifo(Simulator *s) {
#ifdef PPE_HAS_FIFO
    return s->dut.fifo_status | (static_cast<unsigned>(s->dut.fifo_head) << 8);
#else
    (void)s;
    return 0;
#endif
}
std::uint64_t sim_time(Simulator *s) { return s->cycles; }
void sim_set(Simulator *s, unsigned peer_levels) { s->peer_levels = peer_levels; }
void sim_step(Simulator *s, unsigned ticks, bool watch) {
    const unsigned old = s->state();
    for (unsigned i = 0; i < ticks; ++i) {
        s->tick();
        if (watch && s->state() != old) break;
    }
}
}
