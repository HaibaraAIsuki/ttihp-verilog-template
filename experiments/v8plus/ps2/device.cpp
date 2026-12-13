// SPDX-License-Identifier: Apache-2.0
#include "ppe.hpp"
using namespace ppe;
#include "image.hpp"
extern "C" unsigned demo(unsigned) {
    Engine e(0);
    if(!route(true))return 1;
    unsigned parity=1;
    for(unsigned i=0;i<8;i++)parity^=(value>>i)&1;
    for(unsigned i=0;i<2;i++){
        if(e.load(program,3)!=Error::ok)return 2;
        io(128)=0x80000|parity;
        if(e.start(program,value)!=Error::ok)return 3;
        u8 result=0;
        Error outcome=e.wait(result,4000);
        e.park();
        if(outcome==Error::ok)return 0;
        if(outcome!=Error::fault)return 4;
    }
    return 5;
}
