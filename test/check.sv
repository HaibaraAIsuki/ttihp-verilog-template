// SPDX-License-Identifier: Apache-2.0
`timescale 1ns/1ps
module unified_check;
 reg clk=0,ena=0,rst_n=0;
 reg [7:0] ui=0,pads=0;
 wire [7:0] uo,dout,oe;
 reg [7:0] boot[0:8195],tx,rx;
 integer n,fd,trace,rc,i;
 string filename;
 reg swapped;
 tt_um_haibara_ppe1_cplus dut(ui,uo,pads,dout,oe,ena,clk,rst_n);
 function automatic [7:0] map(input [7:0] v);
    map=swapped ? {v[3:0],v[7:4]} : v;
 endfunction
 task tick(input [7:0] x);
  begin ui=x;#9;clk=1;#10;clk=0;#1;end
 endtask
 task wait_off;
  integer j;
  begin
   for(j=0;j<30000 && oe!==0;j=j+1)tick(0);
   if(oe!==0)$fatal(1,"release %h %h",uo,oe);
   tick(0);if(oe!==0)$fatal(1,"guard");
  end
 endtask
 task wait_for(input [7:0] desired);
  integer j;
  begin
   for(j=0;j<20000 && oe===0;j=j+1)tick(0);
   if(oe!==desired)$fatal(1,"lease wanted %h got %h %h",desired,oe,uo);
  end
 endtask
 task pulse;
  begin
   wait_for(1);
   if(dout!==1)$fatal(1,"ordinary PPE pulse");
   wait_off();
  end
 endtask
 task short_stream;
  begin
   wait_for(15);
   if(uo!==8'h10 || dout!==8)$fatal(1,"stream lease %h %h",uo,dout);
   // Send 9 from host, receive E via the independent peer.
   pads=8'he0;tick(8'h19);
   if(dout!==13)$fatal(1,"stream first pair %h",dout);
   pads=8'hf0;tick(0);
   if(dout!==14 || uo!==8'h3e)$fatal(1,"stream second pair %h %h",dout,uo);
   pads=128;tick(8'h20);tick(0);pads=0;
   if(uo!==8'h90)$fatal(1,"stream underflow %h",uo);
   wait_off();
  end
 endtask
 initial begin
  if(!$value$plusargs("case=%s",filename))$fatal(1,"case");
  swapped=filename=="100";
  fd=$fopen({filename,".txt"},"r");
  trace=$fopen({filename,".trace"},"w");
  if(!fd || !trace)$fatal(1,"files");
  repeat(4)tick(0);ena=1;rst_n=1;
  $readmemh({filename,".hex"},boot);
  repeat(4)tick(0);
  for(n=0;n<8196;n=n+1)tick(boot[n]);
  if(uo!==8'h51)$fatal(1,"image");
  tick(8'h40);
  pulse();
  short_stream();
  wait_for(map(15));
  if(map(uo)!==8'h90)$fatal(1,"mac lease %h",uo);
  n=0;
  while(!$feof(fd))begin
   rc=$fscanf(fd,"%h %h\n",tx,rx);
   if(rc!=2)$fatal(1,"vector format");
   ui=map(tx);pads=map(rx);
   #8;
   if(map(oe)!==15 || ^{uo,dout}===1'bx)$fatal(1,"pins %d %h %h %h",n,oe,uo,dout);
   $fdisplay(trace,"%02x %02x",map(uo),map(dout));
   #1;clk=1;#10;clk=0;#1;n=n+1;
  end
  $fclose(trace);
  pads=0;wait_off();
  short_stream();
  pulse();
  repeat(500)tick(0);
  if(uo!==8'hc1 || oe!==0)$fatal(1,"firmware %h",uo);
  $display("PASS %d MAC edges, swap %d, PPE / stream / MAC / stream / PPE",n,swapped);
  $finish;
 end
endmodule
