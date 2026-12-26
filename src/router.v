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
 reg [3:0] ins[0:15];
 // Register two one-hot fields per output when the parked map is written.
 // A lease requires all slots, so unwritten selectors need no reset.
 reg [3:0] out_bank[0:15],out_lane[0:15];
 wire [1:0] bank_index=FULL ? data[7:6] : {data[7],slot[2]};
 reg [15:0] mask,od,written;
 reg [15:0] mapped;
 reg [7:0] gate;
 wire [15:0] selected_data,selected_enable;
 wire invalid = (|data[31:10]) || (data[9] && !slot[3]) ||
                (!FULL && ((data[2]!=slot[2]) || (data[8] && data[6]!=slot[2])));
 genvar j;
 generate for(j=0;j<16;j=j+1) begin: pin
    wire [3:0] si=FULL ? ins[j] : {ins[j][3],j[2],ins[j][1:0]};
    wire [15:0] select={{4{out_bank[j][3]}},{4{out_bank[j][2]}},
                        {4{out_bank[j][1]}},{4{out_bank[j][0]}}} & {4{out_lane[j]}};
    wire value=|(select & logical_out);
    wire drive=|(select & logical_oe);
    assign logical_in[j]=enabled ? physical_in[si] : 1'b1;
    assign selected_data[j]=mask[j] && drive && !od[j] && value;
    assign selected_enable[j]=mask[j] && drive && !(od[j] && value);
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
         ins[slot]<=data[3:0];
         out_bank[slot]<=4'b0001 << bank_index;
         out_lane[slot]<=4'b0001 << data[5:4];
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
   else begin mapped<=selected_data; gate<=selected_enable[15:8];end
 end
 assign physical_out=live && enabled && !guard ? mapped : 0;
 assign pad_oe=live && enabled && !guard ? gate : 0;
endmodule
`default_nettype wire
