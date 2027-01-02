// SPDX-License-Identifier: Apache-2.0
module tb;
  reg clk=0, rst_n=0;
  reg [1:0] mode;
  reg [7:0] ui,pads;
  wire [7:0] uo,dout,oe;
  mac_stream dut(clk,rst_n,mode,32'hedb88320,32'hdebb20e3,ui,pads,uo,dout,oe);
  integer fh,code,idx,edges,n,total=0;
  reg [2:0] tx;
  reg [5:0] rx;
  reg sticky;
  task automatic tick;
    begin #1; clk=1; #1; clk=0; #1; total=total+1; end
  endtask
  initial begin
    fh=$fopen("vectors.txt","r");
    if(!fh) $fatal(1,"no vectors");
    while(!$feof(fh)) begin
      code=$fscanf(fh,"%d %d %d\n",idx,mode,edges);
      if(code!=3) $fatal(1,"bad case header");
      ui=0; pads=0; rst_n=0; tick; rst_n=1;
      for(n=0;n<edges;n=n+1) begin
        code=$fscanf(fh,"%h %h %h %h %h\n",ui,pads,tx,rx,sticky);
        if(code!=5) $fatal(1,"bad vector");
        #1;
        if(oe!==15 || uo[7]!==0 || (ui[4] && uo[4]!==1) ||
           dout[2:0]!==tx || {uo[5],dout[3],uo[3:0]}!==rx || uo[6]!==sticky)
          $fatal(1,"case=%0d edge=%0d got uo=%h dout=%h expected tx=%h rx=%h sticky=%b",
                 idx,n,uo,dout,tx,rx,sticky);
        tick;
      end
      $display("PASS case %0d mode=%0d edges=%0d",idx,mode,edges);
    end
    if(idx!=62) $fatal(1,"unexpected case count");
    $display("PASS all %0d directed cases and %0d edges",idx,total);
    $finish;
  end
endmodule
