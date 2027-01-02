// SPDX-License-Identifier: Apache-2.0
// Identical push-pull program, first on legacy then on leased routes.
typedef unsigned u32;
#define REG(off) (*(volatile u32 *)(0x4000u+(off)))
int demo(unsigned hart) {
    if(hart) return 1;
    for(u32 leased=0;leased<2;leased++){
        if(leased) {
            REG(28)=0;
            if(REG(28)) return 2;
            for(u32 j=0;j<16;j++)
                REG(192+4*j)=(j>=8 && j<12)? 256 + ((j-8)<<6) + j : j;
            REG(28)=1;
            if(REG(28)!=1) return 3;
        }
        for(u32 e=0;e<4;e++) {
            volatile u32 *cmd=(volatile u32 *)(0x4080u+4*e);
            volatile u32 *state=(volatile u32 *)(0x4040u+4*e);
            *cmd=0x10000; *cmd=0x30000;
            *cmd=0x22111; *cmd=0x22100; *cmd=0x20000;
            *cmd=0xd0000+0x9149;
            if((*state&0x800007)!=0x800000) return 4;
            *cmd=0x50003;
            u32 limit=32;
            while((*state&1) && --limit) {}
            if(!limit || (*state&7)!=2) return 5;
            *cmd=0xb0000;
        }
    }
    REG(28)=0;
    if(REG(28) || REG(16)) return 6;
    return 0;
}
