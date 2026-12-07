// SPDX-License-Identifier: Apache-2.0
#include "ppe.hpp"
#include "images.hpp"
#include "sensor.hpp"
using namespace ppe;
static volatile u8 *const samples=reinterpret_cast<volatile u8*>(4096);
static unsigned at=2,stride=4,run=0,last=1,stuff=0,error=0;
static unsigned crc15=0,crc17=65536,crc21=1048576;
static unsigned update(unsigned c,unsigned b,unsigned top,unsigned poly) {
    return ((c<<1)&((top<<1)-1)) ^ ((bool(c&top)!=bool(b))?poly:0);
}
static unsigned raw() {
    if(at>=1024){error=7;return 1;}
    unsigned b=(samples[at>>3]>>(at&7))&1;
    at+=stride;
    last=b;
    return b;
}
static void crcfd(unsigned b){
    crc17=update(crc17,b,65536,0x1685b);
    crc21=update(crc21,b,1048576,0x102899);
}
static unsigned destuff(bool feed=true) {
    if(run==5){
        unsigned prev=last,b=raw();
        if(b==prev)error=1;
        crcfd(b);run=1;++stuff;
    }
    unsigned prev=last,b=raw();
    run=b==prev?run+1:1;
    if(feed)crc15=update(crc15,b,16384,0x4599);
    crcfd(b);
    return b;
}
static unsigned bits(unsigned n,bool feed=true) {
    unsigned v=0;
    while(n--)v=(v<<1)|destuff(feed);
    return v;
}
static void fixed(){
    unsigned prev=last;
    if(raw()==prev)error=3;
}
static unsigned parse(u8 *out){
    if(bits(1))return 2;
    unsigned id=bits(11);
    if(bits(2))return 2;
    unsigned fd=bits(1);
    if(fd){
        if(bits(2)!=1)return 2; // reserved and BRS
        stride=1; at-=3;
        if(bits(1))return 2; // error-active sender
    }
    unsigned dlc=bits(4);
    if(!fd && dlc>8)return 2;
    static constexpr u8 lens[]={0,1,2,3,4,5,6,7,8,12,16,20,24,32,48,64};
    unsigned len=lens[dlc],digest=0;
    for(unsigned i=0;i<len;i++)digest=(digest*33+bits(8))&255;
    if(error)return error;
    if(fd){
        fixed();
        unsigned sc=0;
        for(unsigned j=0;j<4;j++){
            unsigned b=raw();sc=(sc<<1)|b;crcfd(b);
        }
        unsigned g=(stuff&7)^((stuff&7)>>1);
        if(sc!=((g<<1)|((g^(g>>1)^(g>>2))&1)))return 4;
        unsigned crc=0,n=len<=16?17:21;
        for(unsigned i=0;i<n;i++){
            if((i&3)==0)fixed();
            crc=(crc<<1)|raw();
        }
        if(error)return error;
        if(crc!=(len<=16?crc17:crc21))return 5;
        stride=4;
    }else{
        unsigned c=crc15;
        if(bits(15,false)!=c)return 5;
        if(run==5)fixed();
    }
    if(error)return error;
    if(!raw() || raw())return 6; // delimiter and observed dominant ACK
    for(unsigned i=0;i<8;i++)if(!raw())return 6;
    out[1]=id>>8;out[2]=id;out[3]=len;out[4]=digest;
    return error;
}
extern "C" unsigned demo(unsigned){
    Engine e(0);u8 result=0,out[5]={};
    if(!route(true)||e.load(sensor)!=Error::ok||e.start(sensor,0)!=Error::ok)return 1;
    unsigned n=0;out[0]=8;
    for(unsigned budget=0;budget<4000;budget++){
        unsigned s=e.status();
        if(s&4)break;
        if(s&65536){
            if(n>=128)return 2;
            samples[n++]=s>>24;io(128)=0x90000;
        }else if(s&2){
            if(n!=128)return 3;
            out[0]=parse(out);
            break;
        }
    }
    if(e.load(uart)!=Error::ok)return 4;
    for(unsigned i=0;i<(out[0]?1u:5u);i++)
        if(e.start(uart,out[i])!=Error::ok || e.wait(result)!=Error::ok)return 5;
    return 0;
}
