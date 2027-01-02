// SPDX-License-Identifier: Apache-2.0
`timescale 1ns/1ps
module replay;
 reg clk=0, ena=0,rst_n=0;
 reg [7:0] ui=0;
 wire [7:0] uo,oe,dout;
 tt_um_haibara_ppe1_cplus chip(.clk(clk),.ena(ena),.rst_n(rst_n),.ui_in(ui),
   .uo_out(uo),.uio_in(8'h00),.uio_out(dout),.uio_oe(oe));
 reg [7:0] images[0:65567];
 integer received=0,tick=0,i,j;
 wire [31:0] scratch=chip.soc.scratch.data0.words[0];
 always @(posedge clk) if (chip.soc.issue && chip.soc.buf_space && (|chip.soc.strb)) begin
   received=received+1;
   if(chip.soc.a!==32'h1000 || (received==1 && chip.soc.d!==0))
     $fatal(1,"unexpected scratch address or data");
   $display("CPU case %0d accepted store %0d, t=%0d addr=%08h be=%h data=%08h trap=%b",i,received,tick,chip.soc.a,chip.soc.strb,chip.soc.d,chip.soc.trap[0]);
 end
 task step(input [7:0] byte_in); begin
   ui=byte_in; #9;clk=1;#10;clk=0;#1;
   tick=tick+1;
   if (oe!==0) $fatal(1,"unexpected UIO drive");
 end endtask
 initial begin
    $readmemh("images.hex",images);
    for(i=0; i<8; i=i+1) begin
       tick=0;received=0;
       ena=0;rst_n=0;
       repeat(6) step(0);
       ena=1;rst_n=1;
       repeat(6) step(0);
       if (uo!==8'h01) $fatal(1,"release");
       for(j=0;j<8196;j=j+1) step(images[i*8196+j]);
       if (uo!==8'h51) $fatal(1,"upload");
       step(8'h40);
       repeat(60) step(0);
       if (received!=((i==0 || i==4 || i==6) ? 2 : 1) || scratch!==((i==0 || i==4) ? 32'h55 : i==6 ? 32'h00550000 : 0)) $fatal(1,"unexpected memory contents %h",scratch);
       if (uo!==((i==0 || i==4 || i==6) ? 8'hc0 : 8'hd0)) $fatal(1,"unexpected trap flag");
       $display("result %s +%0d scratch=%08h UO=%02h",i<4?"SW":"SH",i%4,scratch,uo);
    end
    $display("PASS all 8 aligned and misaligned scratch RAM cases");
    $finish;
 end
endmodule
