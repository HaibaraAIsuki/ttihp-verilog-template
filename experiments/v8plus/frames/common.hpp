// SPDX-License-Identifier: Apache-2.0
#pragma once
#include "ppe.hpp"
using namespace ppe;
// Explicit scratch windows within the 2 KiB C+ data bank. Only filled bytes are read.
static volatile u8 *const tx=reinterpret_cast<volatile u8*>(0x1000);
static volatile u8 *const rx=reinterpret_cast<volatile u8*>(0x1400);
static bool transfer(const Image& img,unsigned ntx,unsigned nrx){
    const Engine e(0);
    if(ntx>1024 || nrx>1024 || e.load(img)!=Error::ok)return false;
    unsigned put=0,take=0;
    while(put<2 && put<ntx)io(128)=0x80000|tx[put++];
    if(e.start(img,0)!=Error::ok)return false;
    for(unsigned poll=0;poll<50000;++poll){
        unsigned s=e.status();
        if(s&4)return false;
        if((s&(2u<<16)) && put<ntx)io(128)=0x80000|tx[put++];
        if(s&(1u<<16)){
            if(take>=nrx)return false;
            rx[take++]=s>>24;
            io(128)=0x90000;
        }else if(s&2){
            e.park();
            return take==nrx && put==ntx;
        }
    }
    return false;
}
