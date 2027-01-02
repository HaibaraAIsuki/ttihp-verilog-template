// SPDX-License-Identifier: Apache-2.0
// After the full-image boundary, execute a four-word RV32I image, with eight
// symbolic SW destinations. Separate architectural guarantees from observations.
reg [5:0] tick=0;
reg [5:0] nstore=0;
wire to_wide=sample_id[2];
wire unaligned=|sample_id[1:0];
wire [31:0] wr_cpu = wd[0]; wire store_event=issue && (|strb);
always @(posedge clk) begin
    tick<=tick+1;
    assume(rst_n==(tick!=0));
    assume(ui==8'h40);
    if(tick!=0 && store_event) begin
        assert(!unaligned);
        nstore<=nstore+1;
        assert(a==(to_wide ? 32'h4014 : 32'h4004));
        assert(strb==15 && d==1 && !trap[0]);
    end
    if(tick>=3 && $past(live && valid[0] && !ack[0] && be[0]==15 && addr[0]==32'h4014 &&
           !leased && !quiet && !(|active)) && !unaligned)
        assert(wide=={2{$past(wr_cpu[0])}});
    if(tick==30) begin
        assert(nstore==!unaligned && trap[0]==unaligned && !bad);
        assert(wide=={2{to_wide && !unaligned}});
        assert(finished==(!to_wide && !unaligned));
    end
end
generate for(genvar x=0;x<8;x=x+1) begin
    always @(posedge clk) cover(tick==30 && sample_id==x && nstore==!unaligned &&
        trap[0]==unaligned && finished==(!to_wide && !unaligned) &&
        wide=={2{to_wide && !unaligned}});
end endgenerate
