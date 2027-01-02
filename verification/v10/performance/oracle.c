// SPDX-License-Identifier: Apache-2.0
// Independent host replay of the expected ordered data stream digest.
// This is a diagnostic checksum in addition to the hardware byte comparisons.
#include <stdint.h>
#include <stdio.h>
int main(int argc,char **argv){
 if(argc!=2)return 2;
 int full=argv[1][0]=='f';
 uint8_t table[128];
 for(unsigned i=0;i<128;i++) {unsigned v;if(scanf("%x",&v)!=1)return 2;table[i]=v;}
 unsigned exp,seed;
 while(scanf("%u%u",&exp,&seed)==2) {
  if(exp>21||exp<7||seed>255)return 2;
  for(unsigned lane=0;lane<4;lane++){
   uint32_t r=0x31415926;
   for(unsigned q=0;q<(1u<<exp);q++){
    unsigned addr=(31*q+3*lane+seed+(q>>17)*(2*lane+1))%(full||lane<2?128:4);
    uint32_t word=addr*0x1000000u+0xff0000u+0x101u*table[addr];
    r=(r<<1)^((r>>31)*0x04c11db7)^word;
   }
   printf("%08x%c",r,lane==3?'\n':' ');
  }
 }
 return 0;
}
