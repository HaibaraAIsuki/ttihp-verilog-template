// SPDX-License-Identifier: Apache-2.0
// Gate-level activity windows for a clocked idle chip and looping firmware.
// Only the public host pins load and start the image. Measure after setup.
`timescale 1ns/1ps
module activity_tb;
  reg clk=0, rst_n=0, ena=1;
  reg [7:0] ui=9;
  wire [7:0] uo,po,oe;
  wire [7:0] pi=(po & oe) | (~oe & 8'hff);
  tt_um_haibara_ppe1 chip(.clk(clk),.rst_n(rst_n),.ena(ena),.ui_in(ui),
       .uo_out(uo),.uio_in(pi),.uio_out(po),.uio_oe(oe));
  always #10 clk=~clk;
  reg [15:0] code[0:255];
  integer n, samples, active, pattern, i, j, edges, bus_changes;
  reg [7:0] prev;
  reg [1023:0] image, wave;
  task level(input [7:0] v);
    begin @(negedge clk); ui=v; repeat(4) @(posedge clk); end
  endtask
  task frame(input [3:0] cmd,input [15:0] arg);
    integer b;reg[23:0] w;
    begin
      w={4'd0,cmd,arg}; level(9);level(8);
      for(b=23;b>=0;b=b-1) begin level(8|(w[b]<<2));level(10|(w[b]<<2));end
      level(8);level(9);repeat(4) @(negedge clk);
    end
  endtask
  initial begin
    if(!$value$plusargs("image=%s",image) || !$value$plusargs("wave=%s",wave)
       || !$value$plusargs("n=%d",n) || !$value$plusargs("samples=%d",samples)
       || !$value$plusargs("active=%d",active) || !$value$plusargs("pattern=%d",pattern))
         $fatal(1,"missing activity parameters");
    if(n<1 || n>256 || samples<2) $fatal(1,"invalid activity parameters");
    $readmemh(image,code,0,n-1);
    repeat(6) @(negedge clk); rst_n=1; repeat(8) @(negedge clk);
    frame(1,0); for(i=0;i<n;i=i+1) frame(2,code[i]);
    frame(3,0);frame(4,16'ha5);
    if (active) frame(5,n);
    repeat(16) @(negedge clk);
    if(uo !== (active?8'ha1:8'ha0)) $fatal(1,"unexpected pre-window state %h",uo);
    $dumpfile(wave);
    // Flattened physical netlist. This depth includes the mapped cell pins,
    // resolved nets and macro pin names. It omits SRAM behavioral internals.
    $dumpvars(2,chip);
    prev=pi; edges=0; bus_changes=0;
    for(j=0;j<samples;j=j+1) begin
      @(negedge clk);
      if(uo !== (active?8'ha1:8'ha0)) $fatal(1,"lost workload at %0d",j);
      if(pi!==prev) bus_changes=bus_changes+1;
      if(!prev[0] && pi[0]) edges=edges+1;
      prev=pi;
    end
    if(pattern && bus_changes<4) $fatal(1,"no waveform observed");
    if(!pattern && bus_changes) $fatal(1,"unexpected pin activity");
    $display("ACTIVITY window=%0d rising_lane0=%0d pin_changes=%0d state=%02x",samples,edges,bus_changes,uo);
    $finish;
  end
endmodule
