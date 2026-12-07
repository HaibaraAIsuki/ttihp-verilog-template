// SPDX-License-Identifier: Apache-2.0
#include "common.hpp"
#include "profile.hpp"
static unsigned crc(unsigned c,unsigned b){
    c^=b;
    for(int i=0;i<8;++i)c=(c&1)?(c>>1)^0x8408:c>>1;
    return c;
}
static void emit(unsigned &pos,unsigned b){
    tx[pos>>3]|=u8((b&1)<<(pos&7));
    ++pos;
}
static void stuff(unsigned &pos,unsigned &ones,unsigned byte){
    for(int i=0;i<8;++i){
        unsigned bit=(byte>>i)&1;
        emit(pos,bit);
        ones=bit?ones+1:0;
        if(ones==5){emit(pos,0);ones=0;}
    }
}
static bool encode(){
    for(unsigned i=0;i<width;++i)tx[i]=0;
    tx[0]=tx[1]=0x7e;
    unsigned pos=16,ones=0,c=65535;
    for(unsigned b:source){c=crc(c,b);stuff(pos,ones,b);}
    stuff(pos,ones,~c);
    stuff(pos,ones,(~c)>>8);
    for(unsigned i=0;i<8;i++)emit(pos,0x7e>>i);
    return pos<=8*width;
}
static unsigned decode(){
    unsigned start=0,shift=0,end=0;
    for(unsigned i=0;i<8*width;++i){
        shift=(shift>>1)|(((rx[i>>3]>>(i&7))&1)<<7);
        if(i>=7 && shift==0x7e){
            if(start && i+1>start+8){end=i-7;break;}
            start=i+1;
        }
        if(start && (shift&0xfe)==0xfe)return 1;
    }
    if(!end)return 2;
    unsigned count=0,ones=0,b=0,n=0,c=65535,hash=0;
    for(unsigned i=start;i<end;i++){
        unsigned bit=(rx[i>>3]>>(i&7))&1;
        if(ones==5){if(bit)return 1;ones=0;continue;}
        ones=bit?ones+1:0;
        b|=bit<<count;
        if(++count==8){
            c=crc(c,b);
            if(n<payload)hash=hash*31+b;
            n++;count=0;b=0;
        }
    }
    if(count || n!=payload+2 || ones==5)return 2;
    if(c!=0xf0b8)return 3;
    return hash==reference?0:4;
}
extern "C" unsigned demo(unsigned){
    if(!route(true) || !encode())return 1;
    for(unsigned expect:checks){
        if(!transfer(link,width,width))return 2;
        if(decode()!=expect)return 3;
    }
    return 0;
}
