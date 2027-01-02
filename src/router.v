// SPDX-License-Identifier: Apache-2.0
// Runtime pin lease. Configuration is only writable with the previous map parked.
`default_nettype none
module ppe_router #(parameter FULL=0)(
 input wire clk,live,blocked,write_map,control,
 input wire [3:0] slot,
 input wire [31:0] data,
 input wire [15:0] physical_in,logical_out,logical_oe,
 output wire [15:0] logical_in, physical_out,
 output wire [7:0] pad_oe,
 output reg enabled,stream,guard,rejected
);
 reg [3:0] ins[0:15],outs[0:15];
 reg [15:0] mask,od,written;
 reg [15:0] mapped;
 reg [7:0] gate;
 wire [15:0] selected_data,selected_enable;
 wire invalid = (|data[31:10]) || (data[9] && !slot[3]) ||
                (!FULL && ((data[2]!=slot[2]) || (data[8] && data[6]!=slot[2])));
 genvar j;
 generate for(j=0;j<16;j=j+1) begin: pin
    wire [3:0] si=FULL ? ins[j] : {ins[j][3],j[2],ins[j][1:0]};
    wire [3:0] so=FULL ? outs[j] : {outs[j][3],j[2],outs[j][1:0]};
    assign logical_in[j]=enabled ? physical_in[si] : 1'b1;
    assign selected_data[j]=mask[j] && logical_oe[so] && !od[j] && logical_out[so];
    assign selected_enable[j]=mask[j] && logical_oe[so] && !(od[j] && logical_out[so]);
 end endgenerate
 always @(posedge clk) begin
   if(!live) begin
     enabled<=0;stream<=0;guard<=0;rejected<=0;mask<=0;od<=0;written<=0;
   end else if(guard) begin
     guard<=0;
     if(control || write_map) rejected<=1;
   end else if(write_map || control) begin
     if(blocked || (control && write_map)) rejected<=1;
     else if(write_map) begin
       if(enabled || invalid || written[slot]) rejected<=1;
       else begin
         ins[slot]<=data[3:0]; outs[slot]<=data[7:4];
         mask[slot]<=data[8];od[slot]<=data[9];written[slot]<=1;
       end
     end else if(data==0) begin
       enabled<=0;stream<=0;guard<=1;rejected<=0;mask<=0;od<=0;written<=0;
     end else if(!enabled && !rejected && (&written) && (data==1 || data==2)) begin
       enabled<=1;stream<=data==2;guard<=1;
     end else rejected<=1;
   end
 end
 // Half-cycle staging. Direction and data update together from stable selectors.
 // Host must meet the external half-period budget in synchronous stream mode.
 always @(negedge clk) begin
   if(!live || !enabled || guard) begin mapped<=0;gate<=0;end
   else begin
     // Keep the prior driven value across one UIO release edge only.
     // Dedicated UO, streaming, open drain, guard and reset retain their rules.
     mapped[7:0] <= selected_data[7:0];
     mapped[15:8] <= selected_data[15:8] |
         (mapped[15:8] & gate & ~selected_enable[15:8] & ~od[15:8] & {8{!stream}});
     gate <= selected_enable[15:8];
   end
 end
 assign physical_out=live && enabled && !guard ? mapped : 0;
 assign pad_oe=live && enabled && !guard ? gate : 0;
endmodule
`default_nettype wire
