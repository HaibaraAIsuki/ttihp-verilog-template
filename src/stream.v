// SPDX-License-Identifier: Apache-2.0
// All transfers use the rising edge of the same external clock.
// UI and upper UIO are inputs. Only the low UIO nibble may be driven.
`default_nettype none
module generic_stream (
 input wire clk, rst_n, input wire [1:0] mode,
 input wire [7:0] ui, pads, output wire [7:0] uo,dout,oe
);
 // Rate 0 alternates 13 and 12 cycles between opportunities. Rates
 // 1..3 use every second edge, every edge, and two bits on every edge.
 reg [4:0] phase;
 wire pair=mode==3;
 wire step=(mode==0) ? phase==12 || phase==24 : (mode==1) ? phase[0] : 1'b1;
 // Four nibbles per direction. No combinational input-to-output bypass.
 reg [3:0] tx[0:3],rx[0:3];
 reg [1:0] tw,tr,rw,rr,ti,ri;
 reg [2:0] tn,rn;
 reg [3:0] packed_rx;
 reg starved,overrun,started;
 reg hold_h,hold_r;
 reg [3:0] prior_h;
 reg [1:0] prior_r;
 wire [1:0] incoming={pair && pads[5],pads[4]};
 wire [3:0] shifted=tx[tr]>>ti;
 wire [3:0] assembled=pair ? {incoming,packed_rx[3:2]} : {incoming[0],packed_rx[3:1]};
 wire hready=tn!=4;
 wire hvalid=rn!=0;
 wire give=tn!=0 && step;
 wire take=rn!=4 && step;
 wire put=ui[4] && hready;
 wire get=ui[5] && hvalid;
 wire send=give && pads[7];
 wire recv=take && pads[6];
 wire retire=send && (pair ? ti==2 : ti==3);
 wire commit=recv && (pair ? ri==2 : ri==3);
 assign dout={4'b0,take,give,give && pair && shifted[1],give && shifted[0]};
 assign oe=8'h0f;
 assign uo={starved,overrun,hvalid,hready,hvalid ? rx[rr] : 4'b0};
 always @(posedge clk) begin
  if(!rst_n) begin
   phase<=0; tw<=0;tr<=0;rw<=0;rr<=0;ti<=0;ri<=0;tn<=0;rn<=0;packed_rx<=0;
   hold_h<=0;hold_r<=0;starved<=0;overrun<=0;started<=0;
  end else begin
   phase<=mode==0 && phase==24 ? 0 : phase+1'b1;
   if(put)begin tx[tw]<=ui[3:0];tw<=tw+1'b1;end
   if(send)begin started<=1; ti<=ti+(pair ? 2'd2 : 2'd1);end
   if(retire)tr<=tr+1'b1;
   tn<=tn+put-retire;
   if(recv)begin packed_rx<=assembled;ri<=ri+(pair ? 2'd2 : 2'd1);end
   if(commit)begin rx[rw]<=assembled;rw<=rw+1'b1;end
   if(get)rr<=rr+1'b1;
   rn<=rn+commit-get;
   // Demand after transfer has begun, but with no data to consume.
   if(started && step && pads[7] && tn==0)starved<=1;
   // Full queues exert backpressure. Flag only a producer that discards
   // an unaccepted beat (dropping valid or changing its value).
   if((hold_h && (!ui[4] || ui[3:0]!=prior_h)) ||
      (hold_r && (!pads[6] || incoming!=prior_r)))overrun<=1;
   hold_h<=ui[4] && !hready; hold_r<=pads[6] && !take;
   prior_h<=ui[3:0];prior_r<=incoming;
  end
 end
endmodule
`default_nettype wire
