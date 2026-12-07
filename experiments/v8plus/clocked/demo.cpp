// SPDX-License-Identifier: Apache-2.0
#include "ppe.hpp"
#include "pins.hpp"
#include "case.hpp"
using namespace ppe;
extern "C" unsigned demo(unsigned) {
    pins::Map m(false);
    m.output(0,8); m.bidirectional(1,9);m.input(2,10);m.output(3,11);
    m.input(4,12);m.input(5,13);m.input(6,8);m.input(7,11);
    m.output(12,15);
    if(!pins::apply(m))return 1;
    Engine a(0),b(1),report(3);
    if(a.load(main_image)!=Error::ok || report.load(uart)!=Error::ok)return 2;
#if QUAD
    if(b.load(aux)!=Error::ok)return 3;
    // Start the two preloaded engines through adjacent CPU stores.
    io(132)=0x50000|aux.size;
#endif
    io(128)=0x50000|main_image.size;
    u8 buf[10];
    unsigned n=1;
    unsigned s=0;
    for(unsigned budget=0;budget<2000;++budget){
        s=io(64);
        if(s&(1u<<16)){
            if(n>=9)return 4;
            buf[n++]=s>>24;
            io(128)=0x90000;
        }else if(s&6)break;
    }
    if(!(s&6))return 5;
    buf[0]=(s&4)?0xe0:0;
#if QUAD
    u8 val=0;
    if(b.wait(val)!=Error::ok)return 6;
    u8 lo=s>>8;
    for(unsigned k=0;k<2;++k){
        unsigned pos=4-4*k;
        unsigned x=lo>>pos, y=val>>pos;
        buf[n++]=((y&12)<<4)|((x&12)<<2)|((y&3)<<2)|(x&3);
    }
    b.park();
#elif SWD
    if(n<2)return 7;
    unsigned ack=buf[1]>>5;
    buf[1]=ack;
    if(ack!=1)buf[0]=ack==2?0xe2:ack==4?0xe4:0xe7;
    else {
        if(n!=6)return 8;
        unsigned parity=(s>>15)&1;
        for(unsigned i=2;i<n;++i)for(unsigned v=buf[i];v;v>>=1)parity^=v&1;
        if(parity)buf[0]=0xe1;
    }
#elif BISS
    if(buf[0]==0){
        if(n!=4)return 9;
        unsigned msg=(unsigned(buf[1])<<16)|(unsigned(buf[2])<<8)|buf[3];
        unsigned crc=0;
        for(int i=23;i>=6;--i){
            unsigned f=((crc>>5)^(msg>>i))&1;
            crc=((crc<<1)&63)^(f?3:0);
        }
        if((crc^63)!=(msg&63))buf[0]=0xe3;
        else if(!(msg&128))buf[0]=0xe5;
        else if(!(msg&64))buf[0]=0xe6;
    }
#endif
    a.park();
    for(unsigned i=0;i<n;++i){
        u8 ignored=0;
        if(report.start(uart,buf[i])!=Error::ok || report.wait(ignored)!=Error::ok)return 10;
    }
    report.park();
    return pins::park()?0:11;
}
