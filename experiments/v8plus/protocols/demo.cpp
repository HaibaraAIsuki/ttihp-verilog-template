// SPDX-License-Identifier: Apache-2.0
// Single-hart C+ conformance programs. Firmware checks peer data and errors.
#include "ppe.hpp"
using namespace ppe;
#include "case.hpp"

static bool readback(const u8 *expect, unsigned count, u8 &result, bool fault) {
    const Engine channel(0);
    unsigned seen=0;
    for(unsigned budget=0;budget<12000;++budget){
        unsigned s=channel.status();
        if(s & 4)return fault && seen==0;
        if(s & (1u<<16)){
            if(seen>=count || u8(s>>24)!=expect[seen++])return false;
            io(128)=0x90000; // RXPOP
        }else if(s & 2){
            result=u8(s>>8);
            return !fault && seen==count;
        }
    }
    return false;
}
static u8 update(u8 c, u8 v) {
    c^=v;
    for(int i=0;i<8;i++)c=(c<<1)^((c&128)?7:0);
    return c;
}
extern "C" unsigned demo(unsigned){
    const Engine channel(0);
    if(!route(true))return 1;
    unsigned mode=0;
    for(unsigned j=0;j<sizeof(steps)/sizeof(*steps);++j){
        const Step &q=steps[j];
        if(channel.load(q.image,q.drain)!=Error::ok)return 2;
        for(unsigned k=0;k<q.push;++k)io(128)=0x80000|q.tx[k];
        for(unsigned k=0;k<q.rounds;++k){
            u8 result=0;
            u8 data=q.rounds==1 ? q.arg:u8(k);
            if(channel.start(q.image,data)!=Error::ok)return 3;
            if(q.rounds>1 && k==0 && channel.wait(result,1)!=Error::timeout)return 4;
            if(!readback(q.rx,q.pop,result,q.fault))return 5;
            if(q.fault)break;
            if(q.pec){
                u8 c=update(update(update(0,0x80),q.arg),0x81);
                for(unsigned b=0;b<q.pop;b++)c=update(c,q.rx[b]);
                if((c!=result)!=q.badpec)return 6;
                if(!q.badpec && q.arg==0x20)mode=q.rx[0];
                if(!q.badpec && q.arg==0x8b){
                    unsigned m=q.rx[0]|(unsigned(q.rx[1])<<8);
                    if(mode!=23 || ((m<<16)>>(32-mode))!=77824)return 7; // Q16.16, 1.1875 V
                }
            }else if(q.expected<256 && result!=(q.rounds==1?q.expected:(k^q.expected)))return 8;
        }
        channel.park();
    }
    return rejected()?9:0;
}
