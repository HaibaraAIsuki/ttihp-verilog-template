// SPDX-License-Identifier: Apache-2.0
// Drop-in application for the C+ SDK. Compute the Dallas CRC from live RX bytes.
#include "ppe.hpp"
using namespace ppe;
#include "case.hpp"

static u8 update(u8 crc, u8 value) {
    crc ^= value;
    for (unsigned i=0; i<8; ++i) crc = (crc>>1) ^ ((crc&1) ? 0x8c : 0);
    return crc;
}

extern "C" unsigned demo(unsigned) {
    const Engine engine(0);
    if (!route(true)) return 1;
    const Step &q=steps[0];
    if (engine.load(q.image,1)!=Error::ok || engine.start(q.image,0)!=Error::ok) return 2;
    unsigned n=0;
    u8 crc=0;
    bool mismatch=false;
    for (unsigned i=0;i<16000;++i) {
        unsigned status=engine.status();
        if (status&4) return 3;
        if (status&(1u<<16)) {
            if(n>=8) return 4;
            u8 next=u8(status>>24);
            io(128)=0x90000;
            crc=update(crc,next);
            // Check all seven identity bytes. The last byte is checked only by CRC.
            if(n<7 && q.rx[n]!=next) mismatch=true;
            ++n;
        } else if (status&2) {
            if (n!=8 || mismatch) return 5;
            if (crc!=0) return 6;
            engine.park();
            return 0;
        }
    }
    return 7;
}
