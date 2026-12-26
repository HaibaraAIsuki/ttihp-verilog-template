// SPDX-License-Identifier: Apache-2.0
// Run the uninstrumented reference and candidate through the same traces.
`timescale 1ns/1ps
module router_tb #(parameter FULL=1);
 reg clk=0,live=0,blocked=0,write_map=0,control=0;
 reg [3:0] slot=0;
 reg [31:0] data=0,random_q=32'd93004;
 reg [15:0] physical_in=0,logical_out=0,logical_oe=0;
 wire [43:0] pa,pb;
 baseline #(.FULL(FULL)) a(clk,live,blocked,write_map,control,slot,data,
    physical_in,logical_out,logical_oe,pa[43:28],pa[27:12],pa[11:4],
    pa[3],pa[2],pa[1],pa[0]);
 ppe_router #(.FULL(FULL)) b(clk,live,blocked,write_map,control,slot,data,
    physical_in,logical_out,logical_oe,pb[43:28],pb[27:12],pb[11:4],
    pb[3],pb[2],pb[1],pb[0]);
 reg [9:0] map[0:15];
 integer i,trial,s,n,high_z=0,low_od=0,compares=0,vectors=0,steps=0;
 reg [15:0] seen[0:15];
 reg [15:0] expect_data,expect_in;
 reg [7:0] expect_oe;
 reg [23:0] held;
 reg [3:0] index_in,index_out;
 task advance;
  begin
    random_q=random_q^(random_q<<13);
    random_q=random_q^(random_q>>17);
    random_q=random_q^(random_q<<5);
  end
 endtask
 task same;
  begin
    #1; compares=compares+1;
    if(pa!==pb) $fatal(1,"step %d clk %b reference %h candidate %h",steps,clk,pa,pb);
    if(!live && pb[27:4]!==24'b0) $fatal(1,"unsafe reset");
  end
 endtask
 task cycle(input c,w,b,input [3:0] j,input [31:0] d);
  begin
    control=c;write_map=w;blocked=b;slot=j;data=d;
    same; clk=1; same; clk=0; same; steps=steps+1;
  end
 endtask
 task errors;
  begin
    if(pb[0]!==1'b1) $fatal(1,"expected rejection");
    cycle(1,0,0,0,0);
    if(pb[3:0]!==4'b0010) $fatal(1,"park guard");
    cycle(0,0,0,0,0);
    if(pb[3:0]!==0) $fatal(1,"park");
  end
 endtask
 task score;
  integer j;
  reg [3:0] src;
  begin
    expect_data=0;expect_oe=0;expect_in=0;
    for(j=0;j<16;j=j+1) begin
      expect_in[j]=physical_in[map[j][3:0]];
      src=map[j][7:4];
      if(map[j][8] && logical_oe[src]) begin
        if(!map[j][9]) begin
          expect_data[j]=logical_out[src];
          if(j>=8) expect_oe[j-8]=1;
        end else if(logical_out[src]) high_z=high_z+1;
        else begin expect_oe[j-8]=1; low_od=low_od+1; end
      end
    end
    if(pb[43:4]!=={expect_in,expect_data,expect_oe})
      $fatal(1,"trial %d got %h expected %h",trial,pb[43:4],{expect_in,expect_data,expect_oe});
    vectors=vectors+1;
  end
 endtask
 initial begin
    for(i=0;i<16;i=i+1) seen[i]=0;
    // The DUT starts with uninitialized registers.
    cycle(1,1,1,15,32'hFFFFFFFF); live=1;
    cycle(1,0,0,0,1); errors;
    cycle(0,1,0,0,32'h200); errors;
    cycle(0,1,0,0,32'h400); errors;
    cycle(0,1,1,0,32'h100); errors;
    cycle(1,1,0,0,0); errors;
    cycle(0,1,0,0,0); cycle(0,1,0,0,0); errors;
    if(!FULL) begin
      cycle(0,1,0,0,32'h104); errors;
      cycle(0,1,0,0,32'h140); errors;
    end
    cycle(1,0,0,0,0); cycle(0,1,0,0,0); errors;
    for(trial=0;trial<160;trial=trial+1) begin
      // First sixteen maps exercise all possible source indices per output.
      for(i=0;i<16;i=i+1) begin
        advance;
        index_in=trial<16 ? (i^trial) : random_q[3:0];
        index_out=trial<16 ? (i+trial) : random_q[7:4];
        if(!FULL) begin index_in[2]=i[2]; index_out[2]=i[2]; end
        map[i]={i[3]&&random_q[9],trial<16||random_q[8],index_out,index_in};
        seen[i][index_out]=1;
        cycle(0,1,0,i,map[i]);
        if(pb[3:0]!==0) $fatal(1,"valid configuration rejected");
      end
      cycle(1,0,0,0,trial[0] ? 2 : 1);
      if(pb[27:0]!=={24'b0,1'b1,trial[0],2'b10}) $fatal(1,"acquisition guard");
      for(n=0;n<96;n=n+1) begin
        held=pb[27:4];
        advance; logical_out=random_q[15:0]; logical_oe=random_q[31:16];
        advance; physical_in=random_q[15:0];
        control=0;write_map=0;
        same; clk=1; same;
        if(pb[27:4]!==held) $fatal(1,"data changed before falling edge");
        clk=0; same; score; steps=steps+1;
      end
      if(trial%4==0) begin
        // Reset without a rising edge. The output mask must respond immediately.
        live=0; same; live=1; same;
        cycle(0,1,0,0,0);
        if(pb[0]!==1) $fatal(1,"accepted live map change");
        live=0; same; cycle(0,1,1,15,32'hFFFF); live=1;
      end else begin
        cycle(1,0,0,0,0);
        if(pb[27:0]!==28'h2) $fatal(1,"park guard");
        cycle(0,0,0,0,0);
      end
    end
    for(i=0;i<16;i=i+1)
      if(seen[i] !== (FULL ? 16'hFFFF : i[2] ? 16'hF0F0 : 16'h0F0F))
        $fatal(1,"source coverage incomplete");
    if(!low_od||!high_z) $fatal(1,"open drain not exercised");
    $display("PASS FULL=%0d seed=93004 maps=%0d samples=%0d comparisons=%0d low_od=%0d release_od=%0d",FULL,trial,vectors,compares,low_od,high_z);
    $finish;
 end
endmodule
