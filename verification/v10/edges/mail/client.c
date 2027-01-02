// SPDX-License-Identifier: Apache-2.0
#include "transactions.h"
#define IO(a) (*(volatile unsigned *)(a))
int demo(unsigned hart) {
  if(hart) return 1;
  for(unsigned i=0;i<16;i++) IO(0x40c0+4*i)=i; // lease with no output drivers
  IO(0x401c)=1;
  if(IO(0x401c)!=1) return 2;
  for(unsigned c=0;c<2;c++) {
    for(unsigned i=0;i<sizeof(txns[0])/sizeof(txns[0][0]);i++) {
      if(txns[c][i][0]==0x402c && IO(0x4028)!=0xff) return 3;
      IO(txns[c][i][0])=txns[c][i][1];
    }
    if(IO(0x4010)!=0 || IO(0x4028)!=(c?0xf0:0xe0)) return 4;
    for(unsigned i=0;i<4;i++) {
      if((IO(0x4040+4*i)&7)!=((i==0 && !c)?4:2)) return 5;
    }
    if(IO(0x4030)!=(c?0x1ac53:0)) return 6;
    if(IO(0x4034)!=(c?0x1ac53:0x10000) || IO(0x402c)!=(c?0x1ac53:0x10000)) return 7;
    if(IO(0x4038)!=(c?0x1ac53:0x10000)) return 8;
    if(IO(0x403c)!=(c?0x10100:0)) return 9;
  }
  IO(0x401c)=0;
  return IO(0x401c)==0?0:10;
}
