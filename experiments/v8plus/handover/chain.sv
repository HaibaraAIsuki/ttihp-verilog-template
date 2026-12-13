// SPDX-License-Identifier: Apache-2.0
`timescale 1ns/1ps
module chain;
 reg clk=0, ena=1, rst_n=1;
 reg [7:0] ui, pads;
 wire [7:0] uo, dout, oe;
 tt_um_haibara_ppe1_cplus dut(.ui_in(ui),.uo_out(uo),.uio_in(pads),.uio_out(dout),.uio_oe(oe),.ena(ena),.clk(clk),.rst_n(rst_n));
 reg [7:0] action;
 reg [23:0] expected;
 integer f,n=0,rc,seen=0;
 task isolated;
  if ({uo,oe,dout}!==24'b0) $fatal(1,"isolation %d %h %h %h",n,uo,oe,dout);
 endtask
 initial begin
  f=$fopen("../vectors.hex","r");
  if(!f)$fatal(1,"input file");
  while(!$feof(f))begin
   rc=$fscanf(f,"%h %h %h %h\n",action,ui,pads,expected);
   if(rc!=4)$fatal(1,"malformed row %d",n);
   #1;
   if(action==2 || action==3)begin
    if(oe===0 || ^oe===1'bx)$fatal(1,"inactive interruption %d",n);
    if(action==2)ena=0;else rst_n=0;
    #3;isolated();
    ena=1;rst_n=1;
    #3;isolated();
    seen=seen+1;
   end else begin
    ena=1;rst_n=action[0];
    #6;if(!rst_n)isolated();
   end
   #2;clk=1;#8;
   if({uo,oe,(dout & oe)}!==expected)
      $fatal(1,"cycle %d action %d expected %h got %h %h %h",n,action,expected,uo,oe,dout);
   if(!rst_n)isolated();
   #2;clk=0;#1;
   n=n+1;
  end
  $display("PASS %0d clocks %0d inter-edge cuts",n,seen);
  $finish;
 end
endmodule
