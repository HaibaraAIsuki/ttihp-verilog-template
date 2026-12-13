// SPDX-License-Identifier: Apache-2.0
// Read-only IO-Link TYPE_0 and short-address HART Command 0 clients.
#include "ppe.hpp"
using namespace ppe;
#include "config.hpp"

static u8 parity(u8 v){
    v^=v>>4; v^=v>>2; v^=v>>1;
    return (v&1)^(role==22);
}
static u8 fold(u8 v){
    unsigned x=0x52^v;
    unsigned low=(x^(x>>1))&0x55;
    unsigned high=x^(x>>4);
    high^=high>>2;
    return (low&1)|((low>>1)&2)|((low>>2)&4)|((low>>3)&8)|((high&3)<<4);
}
static unsigned request(u8 *b) {
    if(role==17){
        b[0]=0xa2; b[1]=fold(b[0]);return 2;
    }
    for(unsigned i=0;i<5;++i)b[i]=0xff;
    b[5]=2;b[6]=0x80|address;b[7]=0;b[8]=0;
    b[9]=b[5]^b[6]^b[7]^b[8];
    return 10;
}
static u8 validate(u8 *rx,u8 *out){
    if(role==17){
        u8 f=rx[1]&0xc0;
        if((rx[1]&63)!=fold(rx[0]^f))return 4;
        out[0]=rx[0];out[1]=f;
    }else{
        u8 check=0;
        for(unsigned i=0;i<19;++i)check^=rx[i];
        if(check)return 4;
        if(rx[0]!=6 || rx[1]!=(0x80|address) || rx[2]!=0 || rx[3]!=14)return 3;
        if(rx[4]!=0 || rx[5]!=0)return 6;
        if(rx[6]!=254 || rx[10]!=5)return 3;
        out[0]=rx[15];out[1]=rx[16];out[2]=rx[17];out[3]=rx[7];
    }
    return 0;
}
static u8 exchange(const Engine &e,u8 *out){
    u8 tx[10],rx[19],byte=0;
    unsigned length=request(tx);
    io(128)=0x80000|tx[0];io(128)=0x80000|parity(tx[0]);
    if(e.start(program,0)!=Error::ok)return 10;
    unsigned sent=2,seen=0,prefix=0,quiet=0;
    bool got=false;
    for(unsigned i=0;i<290000;++i){
        unsigned s=e.status();
        if(s&4)return 1;
        if(sent<2*length && (s&(2u<<16))){
            u8 next=tx[sent>>1];
            io(128)=0x80000|((sent&1)?parity(next):next);
            ++sent;
        }
        if(s&(1u<<16)){
            u8 value=s>>24;
            io(128)=0x90000;
            quiet=0;
            if(!got){byte=value;got=true;continue;}
            got=false;
            if(parity(byte)!=(value>>7))return 5;
            if(role==22 && seen==0){
                if(byte==255){if(++prefix>20)return 3;continue;}
                if(prefix<5)return 3;
            }
            rx[seen++]=byte;
            if(seen==(role==17?2u:19u))return validate(rx,out);
        }else if((s&2) || ++quiet>(role==17?4000u:90000u))return 2;
    }
    return 2;
}
extern "C" unsigned demo(unsigned) {
    const Engine e(0);
    if(!route(true) || e.load(program)!=Error::ok)return 10;
    u8 report[5]={};
    report[0]=exchange(e,report+1);
    e.park();
    if(e.load(diagnostic)!=Error::ok)return 11;
    for(unsigned i=0;i<5;++i){
        u8 ignored;
        if(e.start(diagnostic,report[i])!=Error::ok || e.wait(ignored,1000)!=Error::ok)return 12;
    }
    e.park();
    return report[0];
}
