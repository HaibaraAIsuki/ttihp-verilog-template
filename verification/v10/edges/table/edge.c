// SPDX-License-Identifier: Apache-2.0
// RV32I firmware for the pin-only independent guard/return witness.
typedef unsigned u32;
static const unsigned short image[256] = {
    0x2111, 0xd701, 0xa580, [128]=0xa108, [192]=0x2111
};
int demo(u32 hart) {
    volatile u32 *cmd=(volatile u32 *)0x4080;
    volatile u32 *status=(volatile u32 *)0x4040;
    if(hart) return 1;
    for(unsigned e=0;e<4;e++){
        cmd[e]=0x10000;
        for(unsigned k=0;k<256;k++) cmd[e]=0x20000 | image[k];
        cmd[e]=0xd46ea;
        cmd[e]=0xa0200;
        if((status[e]&0x800007)!=0x800000) return 2;
        cmd[e]=0xeb601;
        if((status[e]&0x800007)!=0x800000) return 3;
        for(unsigned j=0;j<3;j++) {
            cmd[e]=0x30000;
            cmd[e]=0x50100;
            unsigned limit=64;
            while((status[e]&1) && --limit) {}
            if(!limit || (status[e]&0x800007)!=0x800004) return 4;
            cmd[e]=0xb0000;
        }
        cmd[e]=0x10000;
    }
    return 0;
}
