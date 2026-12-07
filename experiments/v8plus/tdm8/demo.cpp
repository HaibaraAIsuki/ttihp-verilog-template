// SPDX-License-Identifier: Apache-2.0
#include "ppe.hpp"
#include "pins.hpp"
#include "program.hpp"
using namespace ppe;

#if GUARDED
// Treat slot 0 as a sync word, slot 7 as CRC8 over slots 0..6.
// p points at the expected first slot. Guard bytes bound the search.
static unsigned extract(const u8 *p, int shift, unsigned j) {
    unsigned b = unsigned(shift + 8);
    const u8 *q = p - 1 + j + (b >> 3);
    return ((q[0] << 8 | q[1]) >> (8 - (b & 7))) & 255;
}
static bool valid(const u8 *p, int shift) {
    if (extract(p, shift, 0) != 0xa7) return false;
    unsigned crc=0;
    for (unsigned j=0;j<8;++j) {
        crc ^= extract(p, shift, j);
        for (unsigned k=0;k<8;++k)
            crc = ((crc<<1) ^ ((crc & 128) ? 7 : 0)) & 255;
    }
    return !crc;
}
#endif

extern "C" unsigned demo(unsigned) {
    pins::Map m(false);
    m.output(0,8); m.output(1,9); m.output(2,10); m.input(3,11);
    m.output(4,14); m.input(1,14); m.output(12,15);
    if(!pins::apply(m)) return 1;
    Engine a(0), marker_engine(1), report(3);
    if(a.load(audio)!=Error::ok || report.load(uart)!=Error::ok ||
       marker_engine.load(marker)!=Error::ok) return 2;
    auto *raw=reinterpret_cast<u8*>(0x1000);
    auto *res=reinterpret_cast<u8*>(0x1100);
    unsigned sent=2, count=0;
    io(128)=0x80000|samples[0];
    io(128)=0x80000|samples[1];
    io(128)=0x50000|audio.size;
    unsigned status=0;
    for(unsigned k=0;k<5000;++k) {
        status=io(64);
        if((status&(1<<17)) && sent<sizeof(samples)) {
            io(128)=0x80000|samples[sent++];
            if(sent==sizeof(samples)-1) io(132)=0x50000|marker.size;
        }
        if(status&(1u<<16)) {
            if(count>=sizeof samples) return 5;
            raw[count++]=status>>24;
            io(128)=0x90000;
        } else if(status&6) break;
    }
    marker_engine.park(); a.park();
    if((status&6)!=2 || count!=sizeof(samples)) return 6;
#if GUARDED
    count=0;
    for(unsigned i=8;i<sizeof(samples)-8;i+=8) {
        int pos=0;
        unsigned matches=0;
        for(int s=-8;s<=8;++s) {
            if(valid(raw+i,s)) {++matches; pos=s;}
        }
        res[count++]=matches==1 ? u8(pos) : 0x80;
        if(matches==1)
            for(unsigned j=1;j<7;++j) res[count++]=extract(raw+i,pos,j);
    }
#else
    res=raw;
#endif
    for(unsigned i=0;i<count;++i) {
        u8 ignored=0;
        if(report.start(uart,res[i])!=Error::ok || report.wait(ignored)!=Error::ok) return 7;
    }
    report.park();
    return pins::park()?0:8;
}
