// SPDX-License-Identifier: Apache-2.0
// One time step is one half clock after clk2fflogic.
// Use the accepted MMIO word interface. No CPU delays are assumed.
`default_nettype none
module quad;
 localparam N=4, CPUS=1;
 localparam FIRST=24, SEAL=FIRST+4*256, ARM=SEAL+16, FIRE=ARM+1;
 localparam START=FIRE+32;
 reg clk=0;
 always @($global_clock) clk<=!clk;
 reg [11:0] tick=0;
 always @(posedge clk) tick<=tick+1;
 wire live=tick>=2, leased;
 wire [7:0] dout,oe,remapped_uo;
 reg [31:0] a,d;
 reg [15:0] words [0:255];
 reg [9:0] map_values [0:15];
 reg [7:0] oracle [0:127];
 initial begin
   $readmemh("words.hex",words);
   $readmemh("routes.hex",map_values);
   $readmemh("reply.hex",oracle);
 end
 wire [11:0] offset=tick-FIRST;
 wire [11:0] map_index=tick-3;
 always @* begin
   a=0; d=0;
   if(tick>=3 && tick<19) begin
     a=32'h40c0+4*map_index[3:0];
     d=map_values[map_index[3:0]];
   end else if(tick==19) begin
     a=32'h401c; d=1;
   end else if(tick>=FIRST && tick<ARM) begin
     a=32'h4080+4*offset[1:0];
     case(offset[11:2])
       256: d=32'hd@CRC@;
       257: d=32'ha@WINDOW@;
       258: d=32'h30000;
       259: d=32'heb601;
       default: d={16'h0002,words[offset[9:2]]};
     endcase
   end else if(tick==ARM) begin
     a=32'h4028; d=15;
   end else if(tick==FIRE) begin
     a=32'h402c; d=1;
   end
 end
 wire issue=a!=0, io=a[31:8]==24'h40, pick1=0;
 wire [2:0] lane=a[4:2];
 wire [3:0] strb=15;
 wire [N-1:0] command_hit[0:1];
 assign command_hit[0]={a==32'h408c,a==32'h4088,a==32'h4084,a==32'h4080};
 assign command_hit[1]=0;
 wire [11:0] pins;
 wire [7:0] raw_ui=pins[7:0];
 (* anyseq *) reg [3:0] feedback;
 wire [7:0] pads={feedback,pins[11:8]};
 genvar i;
@SOC@

 // Model a synchronous SPI master. The transition scheduled on rising
 // edge k is first sampled by the DUT on edge k+1. Observe the output
 // before the transition, just as a flip-flop in the master does.
 (* anyconst *) reg [27:0] addresses;
 wire [3:0] wrong, missing;
 generate for(i=0;i<4;i=i+1) begin: driver
   localparam LOW=@LOW@, HIGH=4, PERIOD=LOW+HIGH, LEAD=@LEAD@;
   localparam DATA=START+LEAD+24*PERIOD, LAST=DATA+8*PERIOD;
   wire [6:0] addr=addresses[7*i+:7];
   wire [31:0] frame={8'h03,9'h000,addr,8'h00};
   wire [7:0] expected=oracle[addr];
   reg select_n=1, sck=0, mosi=0;
   reg [5:0] bits=0;
   reg [7:0] counter=0;
   reg [3:0] samples=0;
   reg fail=0;
   reg old_oe=0,old_data=0;
   wire data=dout[4+i], drive=oe[4+i];
   assign pins[3*i+:3]={mosi,sck,select_n};
   assign wrong[i]=fail;
   assign missing[i]=samples!=8 || !select_n || sck || drive;
   always @(posedge clk) begin
     if(tick==START) begin
       select_n<=0;mosi<=frame[31];counter<=LEAD+LOW-1;
     end else if(!select_n) begin
       if(tick==LAST+6) select_n<=1;
       if(bits<32) begin
         if(counter!=0) counter<=counter-1;
         else if(!sck) begin
           sck<=1;counter<=HIGH-1;
         end else begin
           sck<=0;bits<=bits+1'b1;counter<=LOW-1;
           if(bits!=31) mosi<=frame[30-bits];
         end
       end
     end
     old_oe<=drive;old_data<=data;
     if(tick>=START && old_oe && !drive && data!=old_data) fail<=1;
     if(tick>=START && (tick<=DATA || tick>=LAST+6) && drive) fail<=1;
     // Independent calendar of board sample edges. Also check the previous
     // sample for the reserve shape, and a subsequent sample for both.
     for(integer b=0;b<8;b=b+1) begin
       if(tick==DATA+b*PERIOD+LOW) begin
         samples<=samples+1'b1;
         if(sck || counter!=0 || select_n || bits!=24+b) fail<=1;
       end
       if(tick>=DATA+b*PERIOD+LOW-@EARLY@ && tick<=DATA+b*PERIOD+LOW+1)
         if(!drive || data!=(expected[7-b]^(@CORRUPT@))) fail<=1;
     end
   end
 end endgenerate
 reg control_error=0;
 always @(posedge clk) begin
   if(tick>=3 && (fault!=0 || deny || rejected!=0 || group_error || publish!=0 || snapshot!=0))
     control_error<=1;
   if(tick>=FIRST && (!leased || stream_mode || quiet || oe[3:0]!=0 || remapped_uo!=0))
     control_error<=1;
   if(tick==FIRE && (launches!=15 || member_ready!=15)) control_error<=1;
   if(tick>FIRE && (active!=15 || done!=0 || armed!=0)) control_error<=1;
 end
 localparam FINISH=START+@BOUND@;
 always @* begin
   // Only query this assertion at 2*FINISH. The bound itself is checked.
   assert(tick==FINISH && !control_error && !wrong && !missing);
 end
endmodule
@OTHER@
