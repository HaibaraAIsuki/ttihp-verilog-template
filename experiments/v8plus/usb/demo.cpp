// SPDX-License-Identifier: Apache-2.0
#include "ppe.hpp"
#include "pins.hpp"
#include "program.hpp"
using namespace ppe;
#if !RESPOND
// Raw DP samples are chronological, bit zero first. The sync field ends at K
// with one consecutive one. A partial last byte occupies its upper bits.
static unsigned decode(u8 *raw,unsigned n,u8 trailer,u8 *pkt,unsigned &bytes){
    if(!n || !trailer)return 0xe4;
    unsigned partial=8;
    while(trailer){--partial;trailer>>=1;}
    --n;
    raw[n]>>=8-partial;
    unsigned last=1,ones=1,count=0,acc=0;
    for(unsigned j=0;j<(n<<3)+partial;++j){
        unsigned level=(raw[j>>3]>>(j&7))&1;
        unsigned b=level==last;last=level;
        if(ones==6){
            if(b)return 0xe1;
            ones=0;continue;
        }
        ones=b?ones+1:0;
        acc|=b<<count;
        if(++count==8){
            if(bytes>=11)return 0xe4;
            pkt[bytes++]=acc;count=acc=0;
        }
    }
    if(ones==6)return 0xe1;
    if(count || !bytes)return 0xe4;
    unsigned id=pkt[0];
    if(((id^(id>>4))&15)!=15)return 0xe2;
    if(id==0x69 || id==0xe1 || id==0x2d){
        if(bytes!=3)return 0xe4;
        // USB CRC5 residue including transmitted CRC bits.
        unsigned c=31;
        for(unsigned j=1;j<3;++j)for(unsigned k=0;k<8;++k)
            c=(c>>1)^(((c^(pkt[j]>>k))&1)?20:0);
        return c==6?0:0xe3;
    }
    if(id==0xc3 || id==0x4b){
        if(bytes<3)return 0xe4;
        unsigned c=65535;
        for(unsigned j=1;j<bytes;++j)for(unsigned k=0;k<8;++k)
            c=(c>>1)^(((c^(pkt[j]>>k))&1)?0xa001:0);
        return c==0xb001?0:0xe3;
    }
    if(id==0xd2 || id==0x5a || id==0x1e)return bytes==1?0:0xe4;
    return 0xe2;
}
#endif

extern "C" unsigned demo(unsigned){
    pins::Map map(false);
    map.bidirectional(0,8);map.bidirectional(1,9);map.output(2,10);map.output(12,15);
    if(!pins::apply(map))return 1;
    Engine a(0),report(3);
    if(a.load(receiver)!=Error::ok || report.load(uart)!=Error::ok)return 2;
    io(128)=0x50000|receiver.size;
    u8 raw[18],response[12];
    unsigned n=0,bytes=0,s=0;
    for(unsigned i=0;i<3000;++i){
        s=io(64);
        if(s&(1u<<16)){
            if(n>=sizeof(raw))return 3;
            raw[n++]=s>>24;
            io(128)=0x90000;
        }else if(s&6)break;
    }
    if(!(s&6))return 4;
    unsigned code=(s&4)?0xe0:0;
#if !RESPOND
    if(!code)code=decode(raw,n,u8(s>>8),response+1,bytes);
#else
    if(n)return 6;
#endif
    response[0]=code;
    a.park();
    for(unsigned i=0;i<(code?1:bytes+1);++i){
        u8 ignored=0;
        if(report.start(uart,response[i])!=Error::ok || report.wait(ignored)!=Error::ok)return 5;
    }
    report.park();
    return pins::park()?0:7;
}
