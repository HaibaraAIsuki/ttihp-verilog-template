// SPDX-License-Identifier: Apache-2.0
// Fixed local RAM-only firmware path. No peripherals are accessed.
`default_nettype none
module scratch_test(input wire clk);
  reg [5:0] tick=0;
  wire running=tick!=0;
  reg ack=0;
  wire trap,valid,fetch;
  wire [31:0] address,wr;
  wire [3:0] be;
  wire issue=running && valid && !ack;
  reg [31:0] response;
  (* anyconst *) reg [1:0] lane;
  (* anyconst *) reg half;
  wire [2:0] width=half ? 3'd1 : 3'd2;
  wire [31:0] store={7'b0,5'd2,5'd1,width,3'b0,lane,7'h23};
  wire misaligned=half ? lane[0] : (|lane);
  picorv32 #(.ENABLE_COUNTERS(0),.ENABLE_COUNTERS64(0)) dut(
    .clk(clk),.resetn(running),.trap(trap),.mem_valid(valid),.mem_instr(fetch),.mem_ready(ack),
    .mem_addr(address),.mem_wdata(wr),.mem_wstrb(be),.mem_rdata(response),
    .irq(0),.pcpi_wr(1'b0),.pcpi_rd(0),.pcpi_wait(1'b0),.pcpi_ready(1'b0));
  reg [31:0] word;
  reg [1:0] count=0;
  wire [31:0] observed=half && lane[1] ? 32'h00550000 : 32'h00000055;
  always @(posedge clk) begin
    tick<=tick+1;
    ack<=issue;
    if(issue && fetch)
       case(address)
          0: response<=32'h000010b7; // LUI x1, 1
          4: response<=32'h0000a023; // SW x0, 0(x1)
          8: response<=32'h05500113; // ADDI x2, x0, 85
         12: response<=store;        // SH or SW x2, lane(x1)
         default: response<=32'h0000006f; // JAL x0, 0
       endcase
    if(issue && !fetch) begin
        assert(address==32'h1000 && be!=0);
        count<=count+1;
        if(be[0]) word[7:0]<=wr[7:0];
        if(be[1]) word[15:8]<=wr[15:8];
        if(be[2]) word[23:16]<=wr[23:16];
        if(be[3]) word[31:24]<=wr[31:24];
        if(!count) assert(wr==0 && be==15);
    end
    if(tick==43) begin
       assert(trap==misaligned);
       assert(count==(misaligned ? 1 : 2));
       assert(word==(misaligned ? 0 : observed));
    end
  end
  generate for(genvar n=0;n<8;n=n+1) begin
     always @(posedge clk)
       cover(tick==43 && {half,lane}==n && trap==misaligned &&
             count==(misaligned ? 1 : 2) && word==(misaligned ? 0 : observed));
  end endgenerate
endmodule
