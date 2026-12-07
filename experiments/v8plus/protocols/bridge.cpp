// SPDX-License-Identifier: Apache-2.0
#include "Vtt_um_haibara_ppe1_cplus.h"
static Vtt_um_haibara_ppe1_cplus d;
extern "C" unsigned tick(unsigned rst_n, unsigned ui, unsigned pads) {
    d.ena=1;
    d.rst_n=rst_n;
    d.ui_in=ui;
    d.uio_in=pads;
    d.clk=0;
    d.eval();
    d.clk=1;
    d.eval();
    return (d.uo_out<<16) | (d.uio_oe<<8) | (d.uio_out & d.uio_oe);
}
