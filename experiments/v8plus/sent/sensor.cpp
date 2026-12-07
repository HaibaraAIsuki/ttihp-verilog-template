// SPDX-License-Identifier: Apache-2.0
#include "ppe.hpp"
#include "images.hpp"
#include "sensor.hpp"
using namespace ppe;

static unsigned decode(const volatile u8 *samples,u8 *v) {
    unsigned prev=1,edges=0,last=0;
    for(unsigned i=0;i<280;i++){
        unsigned level=(samples[i>>3]>>(i&7))&1;
        if(prev && !level){
            unsigned period=i-last;
            if(!edges && i)return 1;
            if(edges==1 && period!=56)return 2;
            if(edges>=2){
                if(period<12 || period>27 || edges>9)return 3;
                v[edges-2]=period-12;
            }
            last=i;
            ++edges;
        }
        prev=level;
    }
    if(edges!=10)return 4;
    unsigned c=5;
    for(unsigned i=1;i<=7;i++){
        for(unsigned j=0;j<4;j++)c=((c<<1)&15)^((c&8)?13:0);
        if(i<7)c^=v[i];
    }
    return c==v[7]?0:5;
}
extern "C" unsigned demo(unsigned) {
    Engine e(0);u8 result=0,v[8]={};
    volatile u8 *samples=reinterpret_cast<volatile u8*>(4096);
    if(!route(true) || e.load(sensor)!=Error::ok || e.start(sensor,0)!=Error::ok)return 1;
    unsigned n=0,code=6;
    for(unsigned budget=0;budget<3000;budget++){
        unsigned s=e.status();
        if(s&4)break;
        if(s&65536){
            if(n>=35)return 2;
            samples[n++]=s>>24;
            io(128)=0x90000;
        } else if(s&2) {
            if(n!=35)return 3;
            code=decode(samples,v);
            break;
        }
    }
    if(e.load(uart)!=Error::ok)return 4;
    for(unsigned i=0;i<(code?1u:5u);i++){
        u8 byte=i?u8((v[2*i-2]<<4)|v[2*i-1]):u8(code);
        if(e.start(uart,byte)!=Error::ok || e.wait(result)!=Error::ok)return 5;
    }
    return 0;
}
