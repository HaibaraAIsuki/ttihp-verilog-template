// SPDX-License-Identifier: Apache-2.0
// Compare nominal digital pulses, including pulses entirely between clock edges.
// No claim about analog minimum pulse width, metastability or partial power loss.
`timescale 1ns/1ps
module pulse_tb;
  reg clk=0, ena=1, rst_n=0;
  reg [7:0] ui=9;
  wire [7:0] uo, data, oe;
  tt_um_haibara_ppe1 dut(.clk(clk),.rst_n(rst_n),.ena(ena),.ui_in(ui),.uo_out(uo),
     .uio_in(8'hff),.uio_out(data),.uio_oe(oe));
  always #10 clk=~clk;
  task lev(input [7:0] v);
   begin @(negedge clk);ui=v;repeat(4) @(posedge clk); end
  endtask
  task send(input [3:0] op,input [15:0] arg);
   integer i;reg[23:0] frame;
   begin
    frame={4'd0,op,arg};lev(9);lev(8);
    for(i=23;i>=0;i=i-1) begin lev(8|(frame[i]<<2));lev(10|(frame[i]<<2));end
    lev(8);lev(9);repeat(6) @(negedge clk);
   end
  endtask
  integer kind,offset,width,old,probe_id,saw,resumed,protected_count,status_fault,framebit;
  reg checking;
  always @(oe) begin
    if(checking && oe!==0) saw=1;
  end
  initial begin
    old=$test$plusargs("old");checking=0;saw=0;
    repeat(6) @(negedge clk);rst_n=1;repeat(10) @(negedge clk);
    resumed=0;protected_count=0;status_fault=0;probe_id=0;
    for(kind=0;kind<2;kind=kind+1) for(offset=1;offset<=19;offset=offset+3)
    for(width=2;width<=14;width=width+4) begin
      send(1,0);send(2,16'h2fff);send(2,16'h9001);send(3,0);send(5,2);
      if(oe!==15 || uo!==8'ha1) $fatal(1,"control did not enter active drive");
      // Offset from a positive edge. Do not schedule an async release exactly
      // on a sampling edge; that would be a real analog timing question.
      @(posedge clk); #(offset+0.125); if(kind) ena=0;else rst_n=0;
      #0.25;if(oe!==0) $fatal(1,"immediate isolation failed");
      #(width-0.25);saw=0;checking=1;if(kind)ena=1;else rst_n=1;
      repeat(6) @(negedge clk);checking=0;
      if(saw)resumed=resumed+1;else protected_count=protected_count+1;
      if(!old && (uo!==8'ha0 || oe!==0 || saw)) $fatal(1,"stale drive, case %0d",probe_id);
      send(11,0);send(5,2);if(uo===8'ha4 && oe===0)status_fault=status_fault+1;
      if(!old && (uo!==8'ha4 || oe!==0)) $fatal(1,"stale image accepted");
      probe_id=probe_id+1;
    end
    if(old && (resumed==0 || protected_count==0)) $fatal(1,"old negative control ineffective");
    if(!old && (resumed || protected_count!=probe_id || status_fault!=probe_id))
      $fatal(1,"missing protection");
    $display("CHECK cases=%0d old=%0d stale_drive=%0d isolated=%0d start_fault=%0d",probe_id,old,resumed,protected_count,status_fault);
    $finish;
  end
endmodule
