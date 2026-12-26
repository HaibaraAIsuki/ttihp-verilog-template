// SPDX-License-Identifier: Apache-2.0
// Synchronous full-duplex RMII. mode[1] selects hardware framing.
// mode[0] selects 100 Mb/s instead of 10 Mb/s.
`default_nettype none
module mac_stream(
 input wire clk,rst_n,input wire [1:0] mode,
 input wire [31:0] polynomial,residue,
 input wire [7:0] ui,pads,output wire [7:0] uo,dout,oe
);
 function [31:0] update;
   input [31:0] crc,poly;
   input [3:0] nibble;
   integer k;
   reg [31:0] w;
   begin
    w=crc;
    for(k=0;k<4;k=k+1)w=(w>>1)^({32{w[0]^nibble[k]}} & poly);
    update=w;
   end
 endfunction
 wire fast=mode[0],framed=mode[1];
 reg [4:0] tx[0:3],rx[0:3];
 reg [1:0] tw,tr,rw,rr;
 reg [2:0] tn,rn;
 reg [3:0] tx_phase,rx_phase;
 reg [8:0] idle;
 // Registered equivalent of |idle. The last gap tick still suppresses TX.
 reg gap_active;
 reg upper,discard,underflow;
 localparam PRE=0,BODY=1,PAD=2,FCS=3;
 reg [1:0] state;
 reg [3:0] count;
 reg [6:0] need;
 reg [31:0] tx_crc;
 wire prefix=framed && state==PRE;
 wire payload=!framed || state==BODY;
 wire tx_en=(tn!=0 || state==PAD || state==FCS) && !gap_active;
 wire [4:0] head=tx[tr];
 wire [3:0] tx_nibble=prefix ? (count==15 ? 4'hd : 4'h5) :
                      state==FCS ? ~tx_crc[3:0] : state==PAD ? 4'b0 : head[3:0];
 wire [1:0] tx_data=upper ? tx_nibble[3:2] : tx_nibble[1:0];
 wire tx_ready=tn!=4;
 wire push=ui[4] && tx_ready && !discard;
 wire last_sample=fast || tx_phase==9;
 wire pop=tx_en && last_sample && upper && payload;
 wire empty_next=tn==1 && !push;
 wire [8:0] gap=fast ? 9'd48 : 9'd480;
 always @(posedge clk) begin
  if(!rst_n)begin
   tw<=0;tr<=0;tn<=0;tx_phase<=0;idle<=0;gap_active<=0;upper<=0;discard<=0;underflow<=0;
   count<=0;need<=120;state<=PRE;tx_crc<=32'hffffffff;
  end else begin
   if(discard && ui[4] && ui[7])discard<=0;
   if(push)begin tx[tw]<={ui[7],ui[3:0]};tw<=tw+1'b1;end
   tn<=tn+push-pop;
   if(gap_active) begin
    idle<=idle-1'b1;
    gap_active<=|idle[8:1];
   end
   if(tx_en)begin
    if(last_sample)begin
     tx_phase<=0;
     upper<=!upper;
     if(upper)begin
      if(prefix)begin
       count<=count+1'b1;
       if(count==15)begin state<=BODY;need<=120;tx_crc<=32'hffffffff;end
      end else if(state==FCS)begin
       tx_crc<=tx_crc>>4;
       count<=count+1'b1;
       if(count==7)begin state<=PRE;count<=0;idle<=gap;gap_active<=1;end
      end else begin
       if(need!=0)need<=need-1'b1;
       tx_crc<=update(tx_crc,polynomial,tx_nibble);
       if(state==PAD)begin
        if(need==1)state<=FCS;
       end else begin
        tr<=tr+1'b1;
        if(head[4])begin
         if(framed)state<=need>1 ? PAD : FCS;
         else begin idle<=gap;gap_active<=1;end
        end else if(empty_next)begin
         discard<=1;underflow<=1;idle<=gap;gap_active<=1;state<=PRE;count<=0;
        end
       end
      end
     end
    end else tx_phase<=tx_phase+1'b1;
   end
  end
 end
 // Sample the second dibit of each nibble to qualify the CRS_DV tail.
 reg receiving,second,bad,dropping,error_seen;
 reg [1:0] low;
 // Count observed prefix nibbles up to the SFD. Once the delimiter
 // arrives, use 16 + body/FCS nibbles so byte parity and frame bounds
 // do not depend on how many leading 5s the PHY delivered.
 reg [11:0] length;
 reg header_error;
 reg [31:0] rx_crc;
 wire [1:0] rxd=pads[5:4];
 wire [3:0] incoming={rxd,low};
 wire rx_start=!receiving && pads[6] && rxd==1;
 wire sample=receiving && rx_phase==0;
 wire nibbled=sample && second;
 wire terminal=nibbled && !pads[6];
 wire consume=ui[5] && rn!=0;
 wire available=rn<3 || (rn==3 && consume);
 wire blocked=nibbled && !terminal && !available;
 wire store=terminal ? (rn!=4 || consume) : (nibbled && !dropping && available);
 wire malformed=framed && (header_error || length<144 || length>3052 || length[0]);
 wire fcs_bad=framed && (rx_crc!=residue);
 wire [3:0] token={malformed,fcs_bad,dropping,bad || pads[7]};
 always @(posedge clk) begin
  if(!rst_n)begin
   rw<=0;rr<=0;rn<=0;rx_phase<=0;receiving<=0;second<=0;bad<=0;
   dropping<=0;error_seen<=0;low<=0;
   length<=0;header_error<=0;rx_crc<=32'hffffffff;
  end else begin
   if(rx_start)begin
    receiving<=1;second<=1;low<=rxd;bad<=pads[7];dropping<=0;
    rx_phase<=fast ? 0 : 9;
    length<=0;header_error<=0;rx_crc<=32'hffffffff;
   end else if(receiving)begin
    if(pads[7])bad<=1;
    if(sample)begin
     rx_phase<=fast ? 0 : 9;
     second<=!second;
     if(!second)low<=rxd;
     if(terminal)receiving<=0;
     if(blocked)dropping<=1;
     if(second && !terminal)begin
      if(length!=4095)length<=length+1'b1;
      if(length<16)begin
       // In framed mode accept 8..15 leading 5s and one D. Keep
       // any earlier error latched. Never synthesize host entries.
       if(framed && length[3] && incoming==4'hd)
          length<=12'd16;
       else if(incoming!=(length==15 ? 4'hd : 4'h5))
          header_error<=1;
      end else rx_crc<=update(rx_crc,polynomial,incoming);
     end
    end else rx_phase<=rx_phase-1'b1;
   end
   if(((receiving || rx_start) && pads[7]) || blocked || (terminal && (!store || |token)))error_seen<=1;
   if(store)begin
    rx[rw]<={terminal,terminal ? token : incoming};
    rw<=rw+1'b1;
   end
   if(consume)rr<=rr+1'b1;
   rn<=rn+store-consume;
  end
 end
 wire [4:0] host_q=rn==0 ? 5'b0 : rx[rr];
 assign uo={underflow,error_seen,rn!=0,tx_ready,host_q[3:0]};
 assign dout={4'b0,host_q[4],tx_en,tx_en ? tx_data : 2'b0};
 assign oe=8'h0f;
endmodule
`default_nettype wire
