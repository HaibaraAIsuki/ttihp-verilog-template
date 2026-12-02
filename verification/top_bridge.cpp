// SPDX-License-Identifier: Apache-2.0
// Public Tiny Tapeout pin boundary for adapter/firmware end-to-end simulations.
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <cstdlib>
#include "Vtt_um_haibara_ppe1.h"

struct Top {
    Vtt_um_haibara_ppe1 dut;
    std::uint64_t ticks=0;
    unsigned peer=255;
    std::FILE *trace=nullptr;
    unsigned repeats=0, arg[7]={};
    void flush_record() {
        if (trace && repeats) {
            std::fprintf(trace,"%u %x %x %x %x %x %x %x\n", repeats,
                         arg[0],arg[1],arg[2],arg[3],arg[4],arg[5],arg[6]);
            repeats=0;
        }
    }
    void record() {
        if (!trace) return;
        unsigned v[]={dut.rst_n,dut.ena,dut.ui_in,peer,dut.uo_out,dut.uio_out,dut.uio_oe};
        if (repeats && std::memcmp(v,arg,sizeof(arg))!=0) flush_record();
        if (!repeats) std::memcpy(arg,v,sizeof(arg));
        ++repeats;
    }
    unsigned pins() const { return dut.uio_out | (static_cast<unsigned>(dut.uio_oe)<<8); }
    void tick() {
        dut.uio_in=(dut.uio_out | ~dut.uio_oe) & peer;
        dut.clk=0; dut.eval(); dut.clk=1; dut.eval(); ++ticks; record();
    }
    explicit Top(const char *path) {
        if (path && *path) {
            trace=std::fopen(path,"w");
            if (!trace) std::abort();
        }
        dut.ui_in=1; dut.rst_n=0; dut.ena=1; dut.clk=0;
        for (int i=0;i<4;i++) tick();
        dut.rst_n=1;
        for (int i=0;i<8;i++) tick();
    }
    ~Top() { if (trace) {flush_record();std::fclose(trace);} }
};
extern "C" {
Top *top_new(const char *trace) {return new Top(trace);}
void top_close(Top *s) {s->dut.final();delete s;}
void top_ui(Top *s,unsigned v) {s->dut.ui_in=v; s->dut.eval();}
void top_peer(Top *s,unsigned v) {s->peer=v;}
unsigned top_uo(Top *s) {return s->dut.uo_out;}
unsigned top_pins(Top *s) {return s->pins();}
std::uint64_t top_time(Top *s) {return s->ticks;}
void top_step(Top *s, unsigned n) {
    unsigned old=s->pins();
    for (unsigned i=0;i<n;i++) {s->tick();if (s->pins()!=old) break;}
}
}
