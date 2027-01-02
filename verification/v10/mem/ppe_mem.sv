// SPDX-License-Identifier: Apache-2.0
`default_nettype none
module ppe_mem(input wire clk,memory_enable,append_ok,
               input wire [7:0] memory_addr, input wire [15:0] arg);
 (* anyconst *) reg [7:0] watch;
 wire [15:0] insn,mout,mview;
 `include "branches.vh"
 wire [15:0] pview=memory[watch];
 wire read_req=memory_enable && !append_ok;
 wire write_hit=memory_enable && append_ok && memory_addr==watch;
 wire read_hit=read_req && memory_addr==watch;
 reg seen=0;
 reg [1:0] phase=0;
 always @(posedge clk) begin
   seen<=1;
   if(!seen) assume(pview==mview);
   else begin
     assert(pview==mview);
     if($past(write_hit)) assert(pview==$past(arg));
     else assert(pview==$past(pview));
     if($past(read_hit)) assert(insn==$past(pview) && mout==$past(mview) && insn==mout);
     if(!$past(read_req)) assert(insn==$past(insn) && mout==$past(mout));
   end
   if(write_hit) phase<=1;
   else if(read_hit && phase==1) phase<=2;
   else if(read_req) phase<=0;
   cover(phase==2 && !memory_enable && insn==16'h7824 && mout==insn);
   cover(phase==2 && write_hit && arg!=insn && mout==insn);
   cover(phase==2 && read_req && memory_addr!=watch && mout==insn);
 end
endmodule
