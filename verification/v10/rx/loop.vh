// SPDX-License-Identifier: Apache-2.0
// Separate closed-loop scenario only. No such assumptions in rx.sby.
// The host offers an arbitrary byte in two cycles. Check every RX nibble
// through the preamble and padded payload, every FCS cycle's visibility,
// and a clean terminal token on return.
(* anyconst *) reg [7:0] l_byte;
reg [8:0] l_time=0;
wire [8:0] l_n=(l_time-4)>>1;
wire [3:0] l_expect=l_n<15 ? 5 : l_n==15 ? 13 :
                    l_n==16 ? l_byte[3:0] : l_n==17 ? l_byte[7:4] : 0;
wire l_data=l_time>=4 && l_time<=290 && !l_time[0];
always @(posedge clk) begin
    l_time<=l_time+1;
    assume(rst_n==(l_time!=0));
    assume(mode==3 && polynomial==32'hedb88320 && residue==32'hdebb20e3);
    assume(pads=={1'b0,dout[2],dout[1:0],4'b0000});
    assume(ui==(l_time==1 ? {4'b0011,l_byte[3:0]} :
                l_time==2 ? {4'b1011,l_byte[7:4]} : 8'h20));
    if(l_time!=0) begin
        assert(uo[7:6]==0);
        assert(dout[2]==(l_time>=2 && l_time<=289));
        assert(uo[5]==(l_data || l_time==292));
        assert(dout[3]==(l_time==292));
        if(l_data && l_n<136) assert(uo[3:0]==l_expect);
        if(l_time==292) assert(uo[3:0]==0);
        if(l_time==1 || l_time==2) assert(uo[4]);
        cover(l_time==292 && uo[5] && dout[3] && uo[3:0]==0);
    end
end
