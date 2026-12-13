// SPDX-License-Identifier: Apache-2.0
#include "ppe.hpp"
#include "pins.hpp"
#include "program.hpp"
using namespace ppe;
extern "C" unsigned demo(unsigned){
    pins::Map m(false);
    m.output(0,8);m.output(4,14);m.input(1,14);
#if !SPDIF
    m.output(1,9);m.output(2,10);m.input(3,11);
#endif
    m.output(12,15);
    if(!pins::apply(m))return 1;
    Engine a(0), report(3);
    if(a.load(audio)!=Error::ok || report.load(uart)!=Error::ok)return 2;
    u8 response[34]; unsigned count=1;
    if(Engine(1).load(marker)!=Error::ok)return 3;
#if SPDIF
    io(128)=0x80000|packets[0][0];
    io(128)=0x80000|packets[0][1];
    io(128)=0x50000|audio.size;
    for(unsigned frame=0;frame<NFRAMES;++frame){
        const u8 *p=packets[order[frame]];
        for(unsigned k=frame?0:2;k<16;++k){
            unsigned cmd=0x80000|p[k];
            for(;;){
                unsigned s=io(64);
                if(s&4)goto stopped;
                if(s&(1<<17))break;
            }
            io(128)=cmd;
            if(frame==NFRAMES-1 && k==5)io(132)=0x50000|marker.size;
        }

    }
    stopped:
    for(unsigned k=0;k<1500;++k){
        unsigned s=io(64);
        if(s&6){response[0]=(s&4)?0xe0:0;goto complete;}
    }
    return 4;
    complete:
    ;
#else
    unsigned sent=2;
    io(128)=0x80000|samples[0];
    io(128)=0x80000|samples[1];
    io(128)=0x50000|audio.size;
    unsigned status=0;
    for(unsigned k=0;k<3000;++k){
        status=io(64);
        if((status&(1<<17)) && sent<sizeof(samples)){
            io(128)=0x80000|samples[sent++];
            if(sizeof(samples)%2==0 && sent==sizeof(samples)-1)io(132)=0x50000|marker.size;
        }
        if(status&(1u<<16)){
            if(count>=sizeof response)return 5;
            response[count++]=status>>24;
            io(128)=0x90000;
        } else if(status&6)break;
    }
    if(!(status&6))return 6;
    response[0]=(status&4)?0xe0:0;
#endif
    Engine(1).park();a.park();
    for(unsigned i=0;i<count;++i){
        u8 ignored=0;
        if(report.start(uart,response[i])!=Error::ok || report.wait(ignored)!=Error::ok)return 7;
    }
    report.park();
    return pins::park()?0:8;
}
