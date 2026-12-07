// SPDX-License-Identifier: Apache-2.0
#include "common.hpp"
static unsigned crc7(const volatile u8 *data){
    unsigned c=0;
    for(unsigned i=0;i<5;i++){
        unsigned v=data[i];
        for(int k=0;k<8;k++){
            c<<=1;
            if((c^v)&128)c^=9;
            v<<=1;
        }
    }
    return ((c&127)<<1)|1;
}
static void header(unsigned cmd,unsigned arg){
    tx[0]=64|cmd;
    for(int i=4;i>0;--i){tx[i]=u8(arg);arg>>=8;}
    tx[5]=crc7(tx);
}
