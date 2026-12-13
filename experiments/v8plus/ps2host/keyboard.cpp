// SPDX-License-Identifier: Apache-2.0
#include "ppe.hpp"
using namespace ppe;
#include "images.hpp"

static u8 odd(u8 v) {
    v^=v>>4;v^=v>>2;v^=v>>1;
    return 1^(v&1);
}
static bool send(const Engine &e,u8 v){
    u8 unused;
    if(e.load(tx,3)!=Error::ok)return false;
    io(128)=0x80000|odd(v);
    if(e.start(tx,v)!=Error::ok || e.wait(unused,4000)!=Error::ok)return false;
    e.park();
    return true;
}
extern "C" unsigned demo(unsigned) {
    Engine e(0);
    u8 last=initial;
    if(!route(true) || !send(e,last))return 1;
    for(unsigned i=0;i<4;++i){
        if(e.load(rx,3)!=Error::ok || e.start(rx,0)!=Error::ok)return 2;
        u8 result;
        if(e.wait(result,6000)!=Error::ok)return 3;
        unsigned state=e.status();
        if(!(state&(1u<<16)))return 4;
        u8 command=state>>24;
        io(128)=0x90000;
        e.park();
        u8 response=0xfe;
        if(odd(command)==(result>>7)){
            if(command==0xfe)response=last;
            else if(command==0xee)response=0xee;
        }
        if(!send(e,response))return 5;
        // A request for retransmission must not replace the prior valid byte.
        if(response!=0xfe)last=response;
    }
    return 0;
}
