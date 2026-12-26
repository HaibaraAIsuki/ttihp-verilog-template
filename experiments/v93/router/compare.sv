// SPDX-License-Identifier: Apache-2.0
module compare #(parameter FULL=1);
 reg clk=0;
 reg [2:0] age=0;
 always @($global_clock) begin
   clk<=!clk;
   if(age<4) age<=age+1;
 end
 (* anyseq *) reg live,blocked,write_map,control;
 (* anyseq *) reg [3:0] slot;
 (* anyseq *) reg [31:0] data;
 (* anyseq *) reg [15:0] physical_in,logical_out,logical_oe;
`ifdef ORDERED_SLOTS
 // Only reachability runs use a round-robin slot order to find short
 // witnesses without a permutation search. Proofs leave the slot free.
 reg [3:0] index=0;
 always @(posedge clk) index<=index+1'b1;
 always @* assume(slot==index);
`endif
 wire [43:0] pa,pb;
 wire [71:0] ca,cb;
 wire [191:0] ma,mb;
 baseline #(.FULL(FULL)) a(clk,live,blocked,write_map,control,slot,data,
    physical_in,logical_out,logical_oe,pa[43:28],pa[27:12],pa[11:4],
    pa[3],pa[2],pa[1],pa[0],ca,ma);
 candidate #(.FULL(FULL)) b(clk,live,blocked,write_map,control,slot,data,
    physical_in,logical_out,logical_oe,pb[43:28],pb[27:12],pb[11:4],
    pb[3],pb[2],pb[1],pb[0],cb,mb);
 always @* begin
    if(age<4) assume(!live);
    if(age>=4) begin
        assert(pa==pb);
        assert(ca==cb);
        assert(ma==mb);
        assert(!pa[3] || (&ca[71:56]));
        cover(live && pa[3] && pa[2] && !pa[1] && (|pa[11:4]));
        cover(live && pa[3] && !pa[2] && !pa[1] && (|pa[27:12]));
        cover(pa[0] && !pa[3]);
        cover(pa[1] && pa[3]);
    end
 end
endmodule
