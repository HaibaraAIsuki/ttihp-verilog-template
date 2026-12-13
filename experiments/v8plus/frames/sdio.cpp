// SPDX-License-Identifier: Apache-2.0
#include "sdcommon.hpp"
#include "profile.hpp"
static unsigned ask(unsigned op,unsigned arg,unsigned& value){
    header(op,arg);
    if(!transfer(native,6,14))return 9;
    unsigned start=0;
    for(;start<64;start++)if(!(rx[start/8]&(128>>(start%8))))break;
    if(start==64)return 1;
    u8 response[6];
    for(unsigned j=0;j<6;j++){
        unsigned i=start/8+j;
        response[j]=u8(((rx[i]<<8)|rx[i+1])>>(8-(start%8)));
    }
    if(response[0]!=(op==5?63:op))return 2;
    if(response[5]!=(op==5?255:crc7(response)))return 3;
    value=0;
    for(unsigned j=1;j<=4;j++)value=(value<<8)|response[j];
    return 0;
}
extern "C" unsigned demo(unsigned){
    unsigned v=0;
    if(!route(true)||!transfer(idle,0,0))return 1;
    if(ask(5,0,v) || !(v&0x70000000) || !(v&0xff8000))return 2;
    if(ask(5,v&0xff8000,v) || !(v&0x80000000))return 3;
    if(ask(3,0,v) || !(v>>16) || (v&0xe000))return 4;
    unsigned rca=v&0xffff0000;
    if(ask(7,rca,v) || (v&0xfff80000))return 5;
    for(unsigned expect:checks){
        unsigned rc=ask(52,address<<9,v);
        if(rc!=expect || (!rc && ((v&0xcb00) || u8(v)!=expected)))return 6;
    }
    return 0;
}
