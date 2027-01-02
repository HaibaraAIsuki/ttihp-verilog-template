// SPDX-License-Identifier: Apache-2.0
`timescale 1ns/1ps
module test;
  reg clk=0,ena=0,rst_n=0;
  reg [7:0] ui=0, image[0:8195];
  wire [7:0] uo,dout,oe;
  tt_um_haibara_ppe1_cplus dut(.clk(clk),.ena(ena),.rst_n(rst_n),.ui_in(ui),.uio_in(8'h00),
    .uo_out(uo),.uio_out(dout),.uio_oe(oe));
  integer t=0,k;
  task step(input [7:0] b); begin
    ui=b; #9; clk=1; #10; clk=0; #1; t=t+1;
    if(oe!==0) $fatal(1,"unexpected UIO drive at tick %0d",t);
  end endtask
`ifndef GL_TEST
  integer event_pos=0, firings=0;
  always @(posedge clk) begin
    if(dut.soc.launches==15) begin event_pos=1; firings=firings+1; end
    if(event_pos>0) begin
      $display("case=%0d FIRE+%0d fault=%b valid=%b SNAP=%b valid_in=%b fresh_in=%b mail=%016h",
         firings,event_pos-1,dut.soc.fault[3:0],dut.soc.mail_valid,dut.soc.snapshot,
         dut.soc.reader_valid,dut.soc.reader_fresh,dut.soc.mail);
      event_pos=(event_pos==11)?0:event_pos+1;
    end
  end
`endif
  initial begin
    $readmemh("boot.hex",image);
    repeat(6) step(0);
    ena=1; rst_n=1;
    repeat(6) step(0);
    if(uo!==8'h01) $fatal(1,"initial release");
    for(k=0;k<8196;k=k+1) step(image[k]);
    if(uo!==8'h51) $fatal(1,"upload");
    step(8'h40);
    while(t<80000 && uo!==8'hc1) begin
      step(0);
      if (uo[5:4]!==0) $fatal(1,"trap or bad access");
    end
    if(uo!==8'hc1) $fatal(1,"firmware assertions not completed");
    $display("PASS both FAIL and END cases, all four slots, statuses, MMIO alias. UO=%02h tick=%0d",uo,t);
    $finish;
  end
endmodule
