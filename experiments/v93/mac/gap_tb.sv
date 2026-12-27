// SPDX-License-Identifier: Apache-2.0
// Queue two end markers. Check the exact last idle edge and the next start.
`default_nettype none
module gap_tb;
  reg clk=0, rst_n=0;
  reg [1:0] mode=0;
  reg [7:0] ui=0;
  wire [7:0] uo,dout,oe,old_uo,old_dout,old_oe;
  mac_stream dut(clk,rst_n,mode,32'hedb88320,32'hdebb20e3,ui,8'b0,uo,dout,oe);
  legacy refmac(clk,rst_n,mode,32'hedb88320,32'hdebb20e3,ui,8'b0,old_uo,old_dout,old_oe);
  integer i, scale, duration, gap;
  task tick(input [7:0] host, input transmitting);
    begin
      ui=host; #4; clk=1; #1;
      if (^{uo,dout,oe}===1'bx || {uo,dout,oe}!=={old_uo,old_dout,old_oe})
        $fatal(1,"MAC output mismatch mode %d",mode);
      if (dout[2]!==transmitting || dut.gap_active!==(dut.idle!=0))
        $fatal(1,"TX gap mismatch mode %d at %0t",mode,$time);
      #4; clk=0; #1;
    end
  endtask
  initial begin
    for(i=0;i<4;i=i+1)begin
      mode=i[1:0]; scale=mode[0] ? 1 : 10;
      duration=(mode[1] ? 288 : 2)*scale;
      gap=48*scale;
      rst_n=0; tick(0,0); rst_n=1;
      tick(8'h95,1); tick(8'h9a,1);
      repeat(duration-2) tick(0,1);
      repeat(gap) tick(0,0);
      repeat(duration) tick(0,1);
      tick(0,0);
      if(!dut.gap_active) $fatal(1,"second gap missing");
      rst_n=0; tick(0,0);
      if(dut.gap_active) $fatal(1,"reset failed");
    end
    $display("PASS MAC 10/100 Mbit/s raw and framed TX gaps and reset");
    $finish;
  end
endmodule
`default_nettype wire
