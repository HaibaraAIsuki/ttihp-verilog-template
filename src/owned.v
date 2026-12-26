// SPDX-License-Identifier: Apache-2.0
// Research wrapper. Nibble-wide synchronous boot writes a full CPU image.
// All memory ports are synchronous, one shared fabric transfer per clock.
`default_nettype none
module bench #(parameter CPUS=1, N=4, EXTRA=2)(
 input wire clk, rst_n, input wire [7:0] ui, pads, raw_ui,
 output wire [7:0] remapped_uo, output wire leased,
 output wire [7:0] uo, dout, oe
);
 reg [31:0] shift;
 reg [2:0] nib;
 reg [10:0] loaded;
 reg go;
 wire [31:0] payload={shift[27:0],ui[3:0]};
 wire push=ui[7] && !go && !loaded[10];
 wire upload=push && nib==7;
 wire live=rst_n && go;
 always @(posedge clk) begin
  if (!rst_n) begin nib<=0; loaded<=0; go<=0; shift<=0; end
  else if (push) begin
   shift<=payload; nib<=nib+1;
   if(upload) loaded<=loaded+1;
  end else if(loaded[10] && ui[6]) go<=1;
 end
 wire [1:0] valid,trap;
 wire [31:0] addr[0:1],wd[0:1];
 wire [3:0] be[0:1];
 reg [1:0] ack;
 reg last;
 wire [1:0] req=valid & ~ack;
 wire pick1=req[1] && (!req[0] || !last);
 wire issue=live && |req;
 wire [31:0] a=addr[pick1], d=wd[pick1];
 wire [3:0] strb=be[pick1];
 wire io=a[31:8]==24'h40;
 wire [2:0] lane=a[4:2];
 wire [31:0] result;
 wire [N-1:0] command_hit[0:1];
 wire [1:0] arm_hit,fire_hit;
 genvar i;
 generate for(i=0;i<2;i=i+1) begin: core
  if(i<CPUS) begin
   // Mirror the PicoRV32 request register enables. Hold the tag through
   // stalls and traps. Reads and partial stores replace it with zero.
   // Only issue on the selected registered request can cause effects.
   wire la_read,la_write;
   wire [31:0] la_addr;
   wire [3:0] la_wstrb;
   wire capture_target=!trap[i] && (la_read || la_write);
   wire word_write=la_write && !la_read && (&la_wstrb);
   reg [N-1:0] commands;
   integer k;
   always @(posedge clk) begin
    if(!live) commands<=0;
    else if(capture_target)
     for(k=0;k<N;k=k+1)
      commands[k]<=word_write && la_addr==32'h4080+4*k;
   end
   assign command_hit[i]=commands;
   reg arm_q,fire_q;
   always @(posedge clk) begin
    if(!live) begin arm_q<=0;fire_q<=0;end
    else if(capture_target) begin
     arm_q<=word_write && la_addr==32'h4028;
     fire_q<=word_write && la_addr==32'h402c;
    end
   end
   assign arm_hit[i]=arm_q;
   assign fire_hit[i]=fire_q;
   picorv32 #(.ENABLE_COUNTERS(0),.ENABLE_COUNTERS64(0)) cpu(
    .clk(clk),.resetn(live),.trap(trap[i]),.mem_valid(valid[i]),
    .mem_la_read(la_read),.mem_la_write(la_write),
    .mem_la_addr(la_addr),.mem_la_wstrb(la_wstrb),
    .mem_ready(ack[i]),.mem_addr(addr[i]),.mem_wdata(wd[i]),
    .mem_wstrb(be[i]),.mem_rdata(result),.irq(32'b0),
    .pcpi_wr(1'b0),.pcpi_rd(32'b0),.pcpi_wait(1'b0),.pcpi_ready(1'b0));
  end else begin
   assign command_hit[i]=0;
   assign arm_hit[i]=0; assign fire_hit[i]=0;
   assign valid[i]=0; assign trap[i]=0; assign addr[i]=0; assign wd[i]=0; assign be[i]=0;
  end
 end endgenerate
 reg [1:0] finished;
 reg bad;
 wire [7:0] active,done,fault,tx,en;
 wire [31:0] state[0:7];
 wire [15:0] pdata,pen,inputs,pout;
 wire [7:0] router_oe,su,sd,se;
 wire stream_mode,quiet,deny;
 wire parked=!(|active) && !(|pen);
 wire config_map=issue && io && a[7:6]==3 && (&strb);
 wire control=issue && a==32'h401c && (&strb);
 wire rate_set=issue && a==32'h4018 && (&strb);
 reg [1:0] rate;
 reg use_mac;
 reg [31:0] polynomial,residue;
 wire set_poly=issue && a==32'h4020 && (&strb);
 wire set_residue=issue && a==32'h4024 && (&strb);
 wire config_locked=leased || quiet || !parked;
 wire bad_rate=|d[31:3] || (d[2] && d[1] && !polynomial[31]);
 wire invalid_acquire=control && d==2 && use_mac && rate[1] && !polynomial[31];
 always @(posedge clk) begin
   if(!live)begin use_mac<=0;polynomial<=0;residue<=0;end
   else if(!config_locked)begin
    if(set_poly)polynomial<=d;
    if(set_residue)residue<=d;
    if(rate_set && !bad_rate)use_mac<=d[2];
   end
 end
 always @(posedge clk) begin
   if(!live) rate<=0;
   else if(rate_set && !config_locked && !bad_rate) rate<=d[1:0];
 end
 wire transferring=live && leased && stream_mode && !quiet;
 wire [7:0] gs,gd,ge,ms,md,me;
 wire [7:0] mac_ui=inputs[6] ? inputs[7:0] : 8'b0;
 generic_stream pipe_io(clk,transferring && !use_mac,rate,inputs[7:0],inputs[15:8],gs,gd,ge);
 mac_stream mac_io(clk,transferring && use_mac,rate,polynomial,residue,mac_ui,inputs[15:8],ms,md,me);
 assign su=use_mac ? {2'b10,ms[5:0]} : gs;
 assign sd=use_mac ? md : gd;
 assign se=use_mac ? me : ge;
 ppe_router #(.FULL(1)) ports(
   .clk(clk),.live(live),.blocked(!parked || invalid_acquire),.write_map(config_map),.control(control),
   .slot(a[5:2]),.data(d),.physical_in({pads,raw_ui}),
   .logical_out(stream_mode ? {sd,su} : pdata),.logical_oe(stream_mode ? {se,8'hff} : pen),
   .logical_in(inputs),.physical_out(pout),.pad_oe(router_oe),
   .enabled(leased),.stream(stream_mode),.guard(quiet),.rejected(deny));
 assign remapped_uo=pout[7:0];
 wire owner = CPUS==1 || lane[0]==pick1;
 wire [N-1:0] targets=issue && owner && !stream_mode && !quiet ? command_hit[pick1] : 0;
 // Group operations are one-shot word writes. A masked group must
 // own an engine lease. Any intervening member command disarms it.
 wire arm=issue && arm_hit[pick1];
 wire fire=issue && fire_hit[pick1];
 wire [3:0] member_ready;
 wire [3:0] launches, armed;
 wire [3:0] addressed=targets;
 wire group_error;
 group_control group(.clk(clk),.live(live),.available(leased && !quiet && !stream_mode && !deny),
    .cancel(control || config_map),.addressed(addressed),.ready(member_ready),
    .arm(arm),.fire(fire),.data(d),.launch(launches),.armed(armed),.error(group_error));

 // V9.1. Each PPE owns one word. Commands only invalidate the
 // addressed writer and rearm its reader. Lease changes flush the bank.
 wire [63:0] pub_data,mail,reader_data;
 wire [3:0] publish,mail_valid,reader_valid,reader_fresh,snapshot;
 wire [7:0] selector;
 wire invalidating_cmd=d[19:16]==1 || d[19:16]==5 || d[19:16]==6 ||
                       d[19:16]==10 || d[19:16]==11;
 wire [3:0] clear_mail=launches | fault[3:0] | (addressed & {4{invalidating_cmd}});
 ppe_mailboxes bank_mail(.clk(clk),.flush(!live || !leased || stream_mode || quiet || control),
    .clear(clear_mail),.publish(publish),.snapshot(snapshot),.publication(pub_data),
    .selector(selector),.words(mail),.valid(mail_valid),.inbox(reader_data),
    .inbox_valid(reader_valid),.inbox_fresh(reader_fresh));
 reg [1:0] rejected,wide;
 wire [7:0] wide_tx,wide_en;
 wire [7:0] owned_mask=CPUS==1 ? 8'hff : (pick1 ? 8'haa : 8'h55);
 wire [7:0] busy_owned=active & owned_mask;
 wire change=issue && a==32'h4014 && (&strb);
 always @(posedge clk) begin
   if(!live) begin rejected<=0; wide<=0; end
   else begin
     if(issue && a==32'h4010 && (&strb)) rejected[pick1]<=0;
     if(issue && io && (a[7:5]==4 || a[7:5]==2) && (!owner || lane>=N))
        rejected[pick1]<=1;
     if((issue && io && a[7:5]==4 && (&strb) && (stream_mode || quiet)) ||
        (rate_set && (config_locked || bad_rate)) ||
        ((set_poly || set_residue) && config_locked)) rejected[pick1]<=1;
     if(group_error) rejected[pick1]<=1;
     if(change) begin
       if(leased || quiet || |busy_owned) rejected[pick1]<=1;
       else if(CPUS==1) wide<={2{d[0]}};
       else wide[pick1]<=d[0];
     end
   end
 end
 generate for(i=0;i<8;i=i+1) begin: engine
  if(i<N) begin
   wire [7:0] po,pe,res,fs,fh;
   wire [15:0] rotated={pads,pads} >> i;
   wire [3:0] bank_pins={pads[6+(i%2)],pads[4+(i%2)],pads[2+(i%2)],pads[i%2]};
   if(i<2) begin: bank_out
     for(genvar j=0;j<4;j=j+1) begin: bit_out
       assign wide_tx[2*j+i]=po[j];
       assign wide_en[2*j+i]=pe[j];
     end
   end
   assign member_ready[i]=fs[7] && !active[i] && !fault[i];
   ppe_engine p(.group_start(launches[i]),.inbox(reader_data[16*i+:16]),.inbox_valid(reader_valid[i]),
    .inbox_fresh(reader_fresh[i]),.inbox_sel(selector[2*i+:2]),.snapshot(snapshot[i]),
    .publish(publish[i]),.publication(pub_data[16*i+:16]),.clk(clk),.rst_n(live),.cmd_valid(targets[i]),
    .cmd(d[19:16]),.arg(d[15:0]),.pin_in(leased ? {4'hf,inputs[4*i+:4]} : wide[i%2] ? {4'hf,bank_pins} : rotated[7:0]),
    .pin_out(po),.pin_oe(pe),.result(res),.running(active[i]),.done(done[i]),
    .fault(fault[i]),.fifo_status(fs),.fifo_head(fh));
   assign pdata[4*i+:4]=po[3:0];
   assign pen[4*i+:4]=pe[3:0];
   assign tx[i]=po[0]; assign en[i]=pe[0];
   assign state[i]={fh,fs,res,5'b0,fault[i],done[i],active[i]};
  end else begin
   assign state[i]=0; assign active[i]=0; assign done[i]=0; assign fault[i]=0;
   assign tx[i]=0; assign en[i]=0;
  end
 end endgenerate
 wire [7:0] mux={4{wide}};
 assign dout=leased ? pout[15:8] : quiet ? 8'b0 : (wide_tx & mux) | (tx & ~mux);
 assign oe=leased ? router_oe : live && !quiet ? ((wide_en & mux) | (en & ~mux)) : 8'b0;
 wire [31:0] ram,buf0,buf1;
 wire [9:0] wordidx=upload ? loaded[9:0] : a[11:2];
 wire cpu_space=a<4096;
 wire buf_space=(a>=4096) && (a<4096+EXTRA*1024);
 wire second=a>=8192;
 bank #(.AW(10)) program_ram(clk,rst_n && (upload || (issue && cpu_space)),
    wordidx,upload ? payload : d,upload ? 4'hf : strb,ram);
 generate
  if(EXTRA>0) begin
   localparam W=EXTRA>=4 ? 10 : (EXTRA>=2 ? 9 : 8);
   bank #(.AW(W)) data0(clk,issue && buf_space && a < 4096+(4<<W),a[W+1:2],d,strb,buf0);
  end else assign buf0=0;
  if(EXTRA==6 || EXTRA==3) begin
   localparam X=EXTRA==6 ? 9 : 8;
   bank #(.AW(X)) data1(clk,issue && buf_space && a >= (EXTRA==6 ? 8192 : 6144),a[X+1:2],d,strb,buf1);
  end else assign buf1=0;
 endgenerate
 reg [1:0] sel;
 reg [31:0] status;
 assign result=sel==0 ? ram : sel==1 ? buf0 : sel==2 ? buf1 : status;
 always @(posedge clk) begin
  if(!live) begin
   last<=1; ack<=0; bad<=0; finished<=0; sel<=0; status<=0;
  end else begin
   ack<=issue ? (pick1 ? 2'b10 : 2'b01) : 0;
   if(issue) begin
    last<=pick1;
    sel<=cpu_space ? 0 : buf_space ? ((EXTRA==3 ? a>=6144 : second) ? 2 : 1) : 3;
    if(a[7:5]==2) status<=owner && lane<N ? state[lane] : 32'h80000000;
    else if(a==32'h4010) status<={31'b0,rejected[pick1]};
    else if(a==32'h401c) status<={28'b0,deny,quiet,stream_mode,leased};
    else if(a==32'h4018) status<={21'b0,use_mac,(transferring ? (use_mac ? ms : gs) : 8'b0),rate};
    else if(a==32'h4020) status<=polynomial;
    else if(a==32'h4024) status<=residue;
    else if(a==32'h4028) status<={24'b0,member_ready,armed};
    else if(a==32'h402c) status<={15'b0,mail_valid[1],mail[31:16]};
    else if(a[31:4]==28'h403 && a[1:0]==0)
       status<={15'b0,mail_valid[a[3:2]],mail[16*a[3:2]+:16]};
    else if(a==32'h4014) status<={31'b0,wide[pick1]};
    else status<={31'b0,pick1};
    if(io && a[7:0]==4 && (&strb)) finished[pick1]<=1;
    if((!cpu_space && !buf_space && !io) || (io && a[7:0]==8 && |strb)) bad<=1;
   end
  end
 end
 assign uo={go,loaded[10],bad,|trap,|fault,|active,finished};
endmodule

// Four independent writers, four non-blocking read ports. Data and
// unread state change only at the rising edge. There is no write bypass.
module ppe_mailboxes(
 input wire clk,flush,
 input wire [3:0] clear,publish,snapshot,
 input wire [63:0] publication,
 input wire [7:0] selector,
 output reg [63:0] words,
 output reg [3:0] valid,
 output wire [63:0] inbox,
 output wire [3:0] inbox_valid,inbox_fresh
);
 genvar w,r;
 generate
  for(w=0;w<4;w=w+1) begin: writer
   always @(posedge clk) begin
    if(flush || clear[w]) begin
     valid[w]<=0;
     words[16*w+:16]<=0;
    end else if(publish[w]) begin
     valid[w]<=1;
     words[16*w+:16]<=publication[16*w+:16];
    end
   end
  end
  for(r=0;r<4;r=r+1) begin: reader
   wire [1:0] source=selector[2*r+:2];
   reg [3:0] unread;
   // A restart forgets this reader's history. A concurrent publication
   // remains unread even if this reader sampled the prior value.
   wire [3:0] consumed=snapshot[r] ? (4'b0001 << source) : 4'b0;
   always @(posedge clk) begin
    if(flush) unread<=0;
    else unread<=~clear & (publish | (clear[r] ? valid : unread & ~consumed));
   end
   assign inbox[16*r+:16]=words[16*source+:16];
   assign inbox_valid[r]=valid[source];
   assign inbox_fresh[r]=unread[source];
  end
 endgenerate
endmodule

module group_control(
 input wire clk,live,available,cancel,arm,fire,
 input wire [3:0] addressed,ready,
 input wire [31:0] data,
 output wire [3:0] launch,
 output reg [3:0] armed,
 output wire error
);
 wire valid_arm = available && data[31:4]==0 && |data[3:0] && !(|(data[3:0] & ~ready));
 wire discard = !live || !available || cancel || |(addressed & armed);
 wire accept = !discard && !arm && data==1 && |armed && !(|(armed & ~ready));
 assign launch = fire && accept ? armed : 4'b0;
 assign error = (arm && !valid_arm) || (fire && !accept);
 always @(posedge clk) begin
    if(discard || fire) armed<=0;
    else if(arm) armed<=valid_arm ? data[3:0] : 4'b0;
 end
endmodule

module bank #(parameter AW=10)(input wire clk, access,input wire [AW-1:0] addr,
 input wire [31:0] d, input wire [3:0] strb,output wire [31:0] q);
`ifdef PPE_PORTABLE_RAM
 reg [31:0] words [0:(1<<AW)-1];
 reg [31:0] r;
 integer k;
 always @(posedge clk) if(access) begin
   if(!(|strb)) r<=words[addr];
   for(k=0;k<4;k=k+1) if(strb[k]) words[addr][k*8+:8]<=d[k*8+:8];
 end
 assign q=r;
`else
 wire [31:0] mask={{8{strb[3]}},{8{strb[2]}},{8{strb[1]}},{8{strb[0]}}};
`define PORTS .A_CLK(clk),.A_MEN(access),.A_WEN(|strb),.A_REN(!(|strb)),.A_ADDR(addr),.A_DIN(d),.A_DOUT(q),.A_BM(mask),.A_DLY(1'b1),.A_BIST_CLK(1'b0),.A_BIST_EN(1'b0),.A_BIST_MEN(1'b0),.A_BIST_WEN(1'b0),.A_BIST_REN(1'b0),.A_BIST_ADDR({AW{1'b0}}),.A_BIST_DIN(32'b0),.A_BIST_BM(32'b0)
 generate
 if(AW==10) RM_IHPSG13_1P_1024x32_c2_bm_bist mb(`PORTS);
 if(AW==9) RM_IHPSG13_1P_512x32_c2_bm_bist mb(`PORTS);
 if(AW==8) RM_IHPSG13_1P_256x32_c2_bm_bist mb(`PORTS);
 endgenerate
`undef PORTS
`endif
endmodule
