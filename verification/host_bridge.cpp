// SPDX-License-Identifier: Apache-2.0
// Actual user-visible wrapper under Verilator. No test reads internal DUT state.
#include "Vtt_um_haibara_ppe1.h"
#include <cstdint>
using Chip = Vtt_um_haibara_ppe1;
struct Lab {
    Chip chip;
    unsigned ext_enable=0, ext_data=0, errors=0, prev_oe=0;
    uint64_t cycle=0;
    void eval() {
        chip.eval();
        unsigned o=chip.uio_out, e=chip.uio_oe;
        if ((o ^ ext_data) & e & ext_enable) ++errors;
        chip.uio_in = ((o & e) | ((~e)&255)) & ((ext_data & ext_enable) | ((~ext_enable)&255));
        chip.eval();
    }
    void ticks(unsigned long n) {
        while(n--) { chip.clk=0; eval(); chip.clk=1; eval(); ++cycle; }
        chip.clk=0; eval();
    }
};
extern "C" {
void *lab_new(){auto *s=new Lab; s->chip.ena=1; s->chip.rst_n=0; s->chip.ui_in=9; s->ticks(5); s->chip.rst_n=1; s->ticks(6); return s;}
void lab_drop(Lab*s){s->chip.final();delete s;}
void lab_write(Lab*s, uint8_t v){s->chip.ui_in=v;s->eval();}
uint8_t lab_read(Lab*s){s->eval();return s->chip.uo_out;}
uint8_t lab_oe(Lab*s){s->eval();return s->chip.uio_oe;}
void lab_ticks(Lab*s,int n){s->ticks(n);}
void lab_control(Lab*s,uint8_t enabled,uint8_t reset_n){s->chip.ena=enabled;s->chip.rst_n=reset_n;s->eval();}
void lab_peer(Lab*s,uint8_t enable, uint8_t value){s->ext_enable=enable;s->ext_data=value;s->eval();}
uint64_t lab_cycle(Lab*s){return s->cycle;}
int lab_errors(Lab*s){return s->errors;}
}
