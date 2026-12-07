// SPDX-License-Identifier: Apache-2.0
#include "ppe.hpp"
using namespace ppe;
#include "profile.hpp"
// Clause 22 MMD gateway. Use address phase, then data with no increment.
static bool wr(unsigned reg,unsigned data){
    const Engine e(0);
    const Image &img=reg==13?control_write:data_write;
    if(e.load(img,2)!=Error::ok)return false;
    io(128)=0x80000|(data&255);
    u8 result=0;
    return e.start(img,data>>8)==Error::ok && e.wait(result)==Error::ok;
}
static bool select(unsigned address){
    return wr(13,31) && wr(14,address) && wr(13,0x401f);
}
static bool set(unsigned address,unsigned data){
    return select(address) && wr(14,data);
}
static bool read_data(unsigned &value){
    const Engine e(0);
    if(e.load(data_read,2)!=Error::ok || e.start(data_read,0)!=Error::ok)return false;
    u8 result=0;
    if(e.wait(result)!=Error::ok)return false;
    value=0;
    for(unsigned i=0;i<2;i++){
        unsigned s=e.status();
        if(!(s&(1u<<16)))return false;
        value=(value<<8)|(s>>24);
        io(128)=0x90000;
    }
    return !(e.status()&(1u<<16));
}
static bool verify(unsigned reg,unsigned value){
    unsigned got;
    return select(reg) && read_data(got) && got==value;
}
static bool configure(){
    if(nodes<2 || nodes>255 || id>=nodes || id==255)return false;
    return set(0xca01,0) && set(0xca02,(nodes<<8)|id) &&
           set(0xca04,32) && set(0xca05,burst) &&
           verify(0xca02,(nodes<<8)|id) && verify(0xca04,32) &&
           verify(0xca05,burst) && set(0xca01,0x8000) && verify(0xca01,0x8000);
}
extern "C" unsigned demo(unsigned){
    if(!route(true))return 1;
    if(!configure()){
        Engine(0).park();
        if(!retry_config || !configure())return 2;
    }else if(retry_config)return 3;
    // Read the actual status separately from the requested enable bit.
    if(!select(0xca03))return 4;
    unsigned status=0;
    for(int attempt=0;attempt<3;attempt++){
        if(!read_data(status))return 5;
        if(status&0x8000)break;
    }
    if(!(status&0x8000)){
        if(!set(0xca01,0))return 6;
        return expect_no_beacon?0:7;
    }
    if(expect_no_beacon)return 8;
    const Engine e(1);
    if(e.load(frame,0)!=Error::ok)return 9;
    for(unsigned i=0;i<1+(burst>>8);++i){
        u8 result=0;
        if(e.start(frame,0)!=Error::ok)return 10;
        Error err=e.wait(result);
        if(i==0 && retry_carrier){
            if(err!=Error::fault || e.load(frame,0)!=Error::ok || e.start(frame,0)!=Error::ok)return 11;
            err=e.wait(result);
        }
        if(err!=Error::ok)return 12;
    }
    e.park();
    return rejected()?13:0;
}
