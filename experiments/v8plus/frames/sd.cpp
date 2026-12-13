// SPDX-License-Identifier: Apache-2.0
#include "sdcommon.hpp"
#include "profile.hpp"
static unsigned command(unsigned op,unsigned arg,const Image &image,unsigned count){
    header(op,arg);
    for(unsigned i=6;i<count;i++)tx[i]=255;
    if(!transfer(image,count,count))return 0;
    for(unsigned i=6;i<14;++i)if(!(rx[i]&128))return i;
    return 0;
}
static unsigned block(){
    unsigned i=command(17,lba,large,536);
    if(!i || rx[i])return 1;
    while(++i<22 && rx[i]==255){}
    if(i>=22 || rx[i]!=254)return 2;
    unsigned c=0,h=0;
    for(unsigned j=0;j<512;j++){
        unsigned b=rx[++i];h=h*31+b;c^=b<<8;
        for(int k=0;k<8;k++)c=(c&0x8000)?(c<<1)^4129:c<<1;
    }
    if((c&65535)!=unsigned((rx[i+1]<<8)|rx[i+2]))return 3;
    return h==reference?0:4;
}
extern "C" unsigned demo(unsigned){
    if(!route(true) || !transfer(idle,0,0))return 1;
    unsigned n=command(0,0,small,20);
    if(!n || rx[n]!=1)return 2;
    n=command(8,0x1aa,small,20);
    if(!n || rx[n]!=1 || rx[n+1] || rx[n+2] || rx[n+3]!=1 || rx[n+4]!=170)return 3;
    for(int i=0;i<4;i++){
        n=command(55,0,small,20);
        if(!n || rx[n]!=1)return 4;
        n=command(41,0x40000000,small,20);
        if(!n || rx[n]>1)return 5;
        if(!rx[n])break;
    }
    if(rx[n])return 6;
    n=command(58,0,small,20);
    if(!n || rx[n] || (rx[n+1]&192)!=192)return 7;
    for(unsigned expect:checks)if(block()!=expect)return 8;
    return 0;
}
