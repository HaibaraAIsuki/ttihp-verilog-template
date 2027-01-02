// SPDX-License-Identifier: Apache-2.0
// Every word index is arbitrary but constant across the trace. Initial
// data are sampled from the two modeled arrays before any write.
reg past_ok=0;
reg [31:0] pmem,smem;
wire cpu_event=go && rst_n && valid[0] && !ack[0];
wire program_req=addr[0][31:12]==0;
wire scratch_req=addr[0][31:11]==21'h2;
wire pw=cpu_event && program_req && addr[0][11:2]==pidx;
wire sw=cpu_event && scratch_req && addr[0][10:2]==sidx;
wire boot_wr=rst_n && upload && loaded[9:0]==pidx;
wire store=|be[0];
wire [31:0] mask_ref={{8{be[0][3]}},{8{be[0][2]}},{8{be[0][1]}},{8{be[0][0]}}};
wire fail_event=cpu_event && ((!program_req && !scratch_req && addr[0][31:8]!=24'h40) ||
                              (addr[0]==32'h4008 && store));
always @(posedge clk) begin
    past_ok<=1;
    if(!past_ok) assume(!rst_n);
    // The top boot sequencer writes only when the controller is stopped.
    if(upload) assume(!go);
    if(!past_ok) begin
        pmem<=pview;
        smem<=sview;
    end else begin
        assert(pview==pmem);
        assert(sview==smem);
        if(boot_wr) pmem<=payload;
        else if(pw && store) pmem<=(pmem & ~mask_ref) | (wd[0] & mask_ref);
        if(sw && store) smem<=(smem & ~mask_ref) | (wd[0] & mask_ref);
        assert(!pick1 && issue==cpu_event);
        assert(ack=={1'b0,$past(cpu_event)});
        assert(!(ack[0] && issue));
        assert(bad==$past(live && (bad || fail_event)));
        if($past(cpu_event)) begin
            assert(sel==($past(program_req) ? 0 : $past(scratch_req) ? 1 : 3));
            if($past(pw && !store)) assert(result==$past(pmem));
            if($past(sw && !store)) assert(result==$past(smem));
        end
        if(!$past(cpu_event && program_req && !store)) assert(ram==$past(ram));
        if(!$past(cpu_event && scratch_req && !store)) assert(buf0==$past(buf0));
    end
end

`ifdef REACH
reg [1:0] pphase=0,sphase=0;
reg seen_boot=0;
always @(posedge clk) begin
   if(!rst_n) begin
       pphase<=0;
       sphase<=0;
       seen_boot<=0;
   end else if(boot_wr) begin
       seen_boot<=1;
       pphase<=0;
   end else if(pw && store) begin
       seen_boot<=0;
       if(be[0]==15 && wd[0]==32'h11223344) pphase<=1;
       else if(pphase==1 && be[0]==2 && wd[0][15:8]==8'haa) pphase<=2;
       else pphase<=0;
   end else if(sw && store) begin
       if(be[0]==15 && wd[0]==32'h55667788) sphase<=1;
       else if(sphase==1 && be[0]==12 && wd[0][31:16]==16'hbbcc) sphase<=2;
       else sphase<=0;
   end
   if(past_ok && ack[0]) begin
       cover($past(pw && !store && seen_boot) && result==32'h01234567);
       cover($past(pw && !store && pphase==2) && result==32'h1122aa44);
       cover($past(sw && !store && sphase==2) && result==32'hbbcc7788);
       cover($past(pw && !store && addr[0]==32'hffc));
       cover($past(sw && !store && addr[0]==32'h1000));
       cover($past(sw && !store && addr[0]==32'h17fc));
       cover($past(cpu_event && addr[0]==32'h1800 && !bad) && bad);
       cover($past(cpu_event && addr[0]==32'h80001000 && !bad) && bad);
   end
end
`endif

`ifdef EXAMPLE
// This witness starts at the program RAM upload interface. The top-level
// nibble transport and CRC are checked separately.
reg [6:0] cycle=0;
reg [2:0] progress=0;
always @(posedge clk) begin
    cycle<=cycle+1;
    assume(rst_n==(cycle>=1));
    assume(go==(cycle>=9));
    assume(upload==(cycle>=1 && cycle<=8));
    if(upload) assume(loaded==cycle-1);
    case(cycle)
       1: assume(payload==32'h000010b7);
       2: assume(payload==32'h45600113);
       3: assume(payload==32'h0020a023);
       4: assume(payload==32'h01200113);
       5: assume(payload==32'h002080a3);
       6: assume(payload==32'h0000a183);
       7: assume(payload==32'h0030a223);
       8: assume(payload==32'h0000006f);
    endcase
    if(cpu_event && scratch_req) begin
       case(progress)
          0: if(addr[0]==32'h1000 && be[0]==15 && wd[0]==32'h456) progress<=1;
          1: if(addr[0]==32'h1000 && be[0]==2 && wd[0][15:8]==8'h12) progress<=2;
          2: if(addr[0]==32'h1000 && !store) progress<=3;
          4: if(addr[0]==32'h1004 && be[0]==15 && wd[0]==32'h1256) progress<=5;
       endcase
    end
    if(progress==3 && ack[0] && result==32'h1256) progress<=4;
    cover(progress==5 && ack[0] && !bad && !trap[0]);
end
`endif
