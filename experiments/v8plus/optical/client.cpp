// SPDX-License-Identifier: Apache-2.0
// Patch symbol-call targets in the scratch bank before loading the PPE.
#include "ppe.hpp"
using namespace ppe;
#include "config.hpp"

static void set(u16 *dst,unsigned i,unsigned bit) {
    if(bit&1)dst[positions[i]]=call_one;
}
static Image build() {
    u16 *dst=reinterpret_cast<u16*>(0x1000);
    for(unsigned i=0;i<sizeof(code)/2;++i)dst[i]=code[i];
    if(role==27){
        const u8 b[]={addr,u8(~addr),value,u8(~value)};
        for(unsigned i=0;i<32;++i)set(dst,i,b[i>>3]>>(i&7));
    }else if(role==28){
        for(unsigned j=0;j<2;++j){
            unsigned message=0x3000|((j&flip)<<11)|(addr<<6)|value;
            for(unsigned i=0;i<14;++i){
                unsigned b=message>>(13-i);
                set(dst,28*j+2*i,~b);
                set(dst,28*j+2*i+1,b);
            }
        }
    }else{
        unsigned frame=0x10000|((2*addr+1)<<8)|value;
        for(unsigned i=0;i<17;++i)set(dst,i,frame>>(16-i));
    }
    u16 crc=65535;
    for(unsigned i=0;i<sizeof(code)/2;++i){
        crc^=dst[i];
        for(unsigned j=0;j<16;++j)crc=(crc<<1)^((crc&32768)?0x1021:0);
    }
    return Image{dst,sizeof(code)/2,crc};
}
static int decode(unsigned v,unsigned n) {
    unsigned data=0;
    while(n--){
        unsigned pair=(v>>(2*n))&3;
        if(pair!=1 && pair!=2)return -1;
        data=(data<<1)|(pair&1);
    }
    return data;
}
static u8 response(u8 *r,unsigned n,u8 *out) {
    if(role==27){
        if(n!=4)return 2;
        if((r[0]^r[1])!=255 || (r[2]^r[3])!=255)return 4;
        out[0]=~r[0];out[1]=~r[2];out[2]=1;
    }else if(role==28){
        if(n!=8)return 2;
        unsigned previous=0;
        for(unsigned j=0;j<2;++j){
            const u8 *p=r+4*j;
            unsigned v=(unsigned(p[0])<<19)|(unsigned(p[1])<<11)|(unsigned(p[2])<<3)|(p[3]&7);
            int key=decode(v,14);
            if(key<0 || (key>>12)!=3)return 3;
            if(j==1){
                if((previous^key)&2047)return 5;
                out[0]=(key>>6)&31;out[1]=key&63;out[2]=((previous^key)>>11)&1;
                out[3]=(key>>11)&1;
            }
            previous=key;
        }
    }else{
        if(n!=3)return 2;
        int word=decode((unsigned(r[0])<<10)|(unsigned(r[1])<<2)|(r[2]&3),9);
        if(word<256)return 3;
        out[0]=word;
    }
    return 0;
}
static u8 exchange(const Engine &engine,u8 *out) {
    const Image image=build();
    if(engine.load(image)!=Error::ok || engine.start(image,0)!=Error::ok)return 10;
    u8 r[8];unsigned n=0;
    for(unsigned i=0;i<300000;++i){
        unsigned s=engine.status();
        if(s&4)return 1;
        if(s&(1u<<16)){
            if(n==8)return 6;
            r[n++]=s>>24;
            io(128)=0x90000;
        }else if(s&2)return response(r,n,out);
    }
    return 2;
}
extern "C" unsigned demo(unsigned) {
    const Engine e(0);
    if(!route(true))return 11;
    u8 report[5]={};
    report[0]=exchange(e,report+1);
    e.park();
    if(e.load(report_image)!=Error::ok)return 12;
    for(unsigned i=0;i<5;++i){
        u8 ignored;
        if(e.start(report_image,report[i])!=Error::ok || e.wait(ignored,1000)!=Error::ok)return 13;
    }
    e.park();
    return report[0];
}
