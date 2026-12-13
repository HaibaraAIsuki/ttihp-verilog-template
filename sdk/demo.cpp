// SPDX-License-Identifier: Apache-2.0
#include "ppe.hpp"
using namespace ppe;

// Write all sixteen routes for each lease. The involution swaps physical
// nibbles in both directions and crosses both grouped bank boundaries.
static bool acquire(unsigned selector,unsigned flip){
    io(24)=selector;
    if(rejected())return false;
    for(unsigned i=0;i<16;++i){
        unsigned logical=i^flip;
        io(192+4*i)=logical|(logical<12 ? ((logical<<4)|256):0);
    }
    io(28)=2;
    return (io(28)&15)==3;
}
static bool release(){
    io(28)=0;
    return io(28)==0;
}
static bool stream(){
    if(!acquire(3,0))return false;
    for(unsigned i=0;i<2048;++i){
        unsigned value=io(24);
        if((value&1027)!=3 || (value&256))return false;
        if(value&512)return release();
    }
    return false;
}
extern "C" unsigned demo(unsigned){
    io(24)=6;
    if(!rejected() || io(24)!=0)return 1;
    acknowledge();
    io(32)=0xedb88320;
    io(36)=0xdebb20e3;
    // Block edits while an ordinary PPE is active.
    if(Engine(0).load(pulse)!=Error::ok || Engine(0).start(pulse,0)!=Error::ok)return 2;
    io(32)=0;
    if(!rejected() || io(32)!=0xedb88320)return 3;
    acknowledge();
    u8 answer=0;
    if(Engine(0).wait(answer)!=Error::ok)return 4;
    Engine(0).park();
    if(!stream())return 5;
    // Recheck the programmed coefficient on acquisition after a stale rate
    // selection, then recover from rejection via explicit PARK.
    io(24)=6;
    io(32)=0;
    for(unsigned i=0;i<16;++i)io(192+4*i)=i;
    io(28)=2;
    if((io(28)&9)!=8 || !release())return 6;
    io(32)=0xedb88320;
    constexpr unsigned mode=FAST ? 7 : 6;
    if(!acquire(mode,FAST ? 4 : 0))return 7;
    io(32)=0xffffffff;
    if(!rejected() || io(32)!=0xedb88320)return 8;
    acknowledge();
    io(36)=0;
    if(!rejected() || io(36)!=0xdebb20e3)return 9;
    acknowledge();
    io(24)=3;
    if(!rejected() || (io(24)&1027)!=(1024|(mode&3)))return 10;
    acknowledge();
    io(128)=0x50000|pulse.size;
    if(!rejected() || (io(64)&1))return 11;
    acknowledge();
    io(192)=0;
    if((io(28)&15)!=11)return 12;
    while(!(io(24)&512)){}
    if(!(io(24)&256))return 13;
    for(unsigned n=0;n<512;++n)if((io(24)&1027)!=(1024|(mode&3)))return 14;
    if(!release() || !stream())return 15;
    io(128)=0x30000;
    if(Engine(0).start(pulse,0)!=Error::ok || Engine(0).wait(answer)!=Error::ok)return 16;
    Engine(0).park();
    return rejected()?17:0;
}
