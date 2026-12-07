// SPDX-License-Identifier: Apache-2.0
#include "ppe.hpp"
using namespace ppe;
#include "frame.hpp"

// On each run the PPE emits the break and start code and consumes the FIFO
// one slot at a time. A short producer on the first pass exercises timeout.
extern "C" unsigned demo(unsigned){
    const Engine channel(0);
    if(!route(true))return 1;
    for(unsigned frame=0;frame<2;++frame){
        const bool starve=frame==0 && inject;
        if(channel.load(program)!=Error::ok)return 2;
        if(channel.start(program,0)!=Error::ok)return 3;
        unsigned sent=0;
        bool terminal=false;
        for(unsigned budget=0;budget<80000;++budget){
            unsigned status=channel.status();
            if(status & 6){
                if((status&6)!=(starve?4:2) || sent!=sizeof(payload)-starve)return 4;
                terminal=true;
                break;
            }
            if((status&(2u<<16)) && sent<sizeof(payload)-starve)
                io(128)=0x80000|payload[sent++];
        }
        if(!terminal)return 5;
        channel.park();
    }
    return rejected()?6:0;
}
