// SPDX-License-Identifier: Apache-2.0
// Protocol arithmetic and receive decisions run on the target RV32I core.
#include "ppe.hpp"
using namespace ppe;
#include "config.hpp"
enum : u8 { OK=0, PHYSICAL=1, TIMEOUT=2, FORMAT=3, CHECK=4, OVERFLOW=5, EXCEPTION=0x80 };

static u16 rtu_crc(const u8 *b,unsigned n) {
    u16 r=0xffff;
    while(n--) {
        r^=*b++;
        for(unsigned bit=0;bit<8;++bit)r=(r>>1)^((r&1)?0xa001:0);
    }
    return r;
}
static u8 ascii_hex(u8 v){return v<10?'0'+v:'A'+v-10;}
static unsigned unhex(u8 v){
    if(v>='0' && v<='9')return v-'0';
    return v>='A' && v<='F'?v-'A'+10:16;
}
static u8 pid(u8 v) {
    unsigned a=(v^(v>>1)^(v>>2)^(v>>4))&1;
    unsigned b=(1^(v>>1)^(v>>3)^(v>>4)^(v>>5))&1;
    return v|(a<<6)|(b<<7);
}
static unsigned request(u8 *tx) {
    if(role==15){tx[0]=0x55;tx[1]=pid(identifier);return 2;}
    if(role==26){
        tx[0]=0x90|identifier;tx[1]=address>>8;tx[2]=0x60;tx[3]=address&127;
        tx[4]=0xf8;tx[5]=0;return 6;
    }
    const u8 b[6]={identifier,3,u8(address>>8),u8(address),0,1};
    if(role==11){
        for(unsigned i=0;i<6;++i)tx[i]=b[i];
        u16 c=rtu_crc(b,6);
        tx[6]=c;tx[7]=c>>8;return 8;
    }
    tx[0]=':';
    u8 c=0;
    for(unsigned i=0;i<7;++i){
        u8 v=i==6?u8(0-c):b[i];
        c+=v;
        tx[2*i+1]=ascii_hex(v>>4);tx[2*i+2]=ascii_hex(v&15);
    }
    tx[15]='\r';tx[16]='\n';return 17;
}
static u8 modbus(u8 *b,unsigned n,u8 *result) {
    if(role==12) {
        if(n<11 || !(n&1) || b[0]!=':' || b[n-2]!='\r' || b[n-1]!='\n')return FORMAT;
        u8 total=0;
        n=(n-3)>>1;
        for(unsigned i=0;i<n;++i){
            unsigned a=unhex(b[1+2*i]),c=unhex(b[2+2*i]);
            if(a>15 || c>15)return FORMAT;
            b[i]=(a<<4)|c;total+=b[i];
        }
        if(total)return CHECK;
        --n;
    }else{
        if(n<5)return FORMAT;
        if(rtu_crc(b,n))return CHECK;
        n-=2;
    }
    if(b[0]!=identifier)return FORMAT;
    if(n==3 && b[1]==0x83 && b[2]!=0){result[0]=b[2];return EXCEPTION;}
    if(n!=5 || b[1]!=3 || b[2]!=2)return FORMAT;
    result[0]=b[3];result[1]=b[4];return OK;
}
static u8 exchange(const Engine &e,u8 *result) {
    u8 tx[17],rx[24];
    unsigned size=request(tx);
    for(unsigned i=0;i<2;++i)io(128)=0x80000|tx[i];
    if(e.start(program,0)!=Error::ok)return PHYSICAL;
    unsigned sent=2,seen=0,quiet=0;
    unsigned status=0,notes=0,clocks=0,first=0;
    bool pending=false;
    for(unsigned budget=0;budget<50000;++budget) {
        unsigned s=e.status();
        if(s&4)return PHYSICAL;
        if(sent<size && (s&(2u<<16))) io(128)=0x80000|tx[sent++];
        if(s&(1u<<16)){
            u8 v=s>>24;
            io(128)=0x90000;
            quiet=0;
            if(role==26){
                if(v==0xf8){++clocks;continue;}
                if(v&128){
                    if((v&0xf0)!=0x90 || pending)return FORMAT;
                    status=v;continue;
                }
                if(!status)return FORMAT;
                if(!pending){first=v;pending=true;continue;}
                pending=false;
                if(++notes==2){
                    result[0]=first;result[1]=v;result[2]=clocks;result[3]=status;
                    return OK;
                }
                continue;
            }
            if(seen==sizeof(rx))return OVERFLOW;
            rx[seen++]=role==12?v>>1:v;
            if(role==12 && rx[seen-1]=='\n')return modbus(rx,seen,result);
            if(role==15 && seen==3){
                unsigned sum=pid(identifier)+rx[0]+rx[1];
                while(sum>255)sum=(sum&255)+(sum>>8);
                if(u8(~sum)!=rx[2])return CHECK;
                result[0]=rx[0];result[1]=rx[1];return OK;
            }
        }else if(role==11 && (s&2))return modbus(rx,seen,result);
        else if(++quiet>(role==15?1800u:role==26?2400u:18000u))return TIMEOUT;
    }
    return TIMEOUT;
}
extern "C" unsigned demo(unsigned) {
    const Engine e(0);
    if(!route(true) || e.load(program)!=Error::ok)return 10;
    u8 report[5]={};
    report[0]=exchange(e,report+1);
    e.park();
    if(e.load(diagnostic)!=Error::ok)return 11;
    for(unsigned i=0;i<5;++i) {
        u8 ignored;
        if(e.start(diagnostic,report[i])!=Error::ok || e.wait(ignored,1000)!=Error::ok)return 12;
    }
    e.park();
    return (report[0]==OK || report[0]==EXCEPTION)?0:13;
}
