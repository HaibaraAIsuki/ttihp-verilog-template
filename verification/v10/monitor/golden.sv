// SPDX-License-Identifier: Apache-2.0
`timescale 1ns/1ps
module model;
    reg clk=0, live=0;
    reg [7:0] ui,pad;
    wire [7:0] uo,dout,oe;
    tt_um_haibara_ppe1_cplus dut(.clk(clk),.rst_n(live),.ena(live),.ui_in(ui),
        .uo_out(uo),.uio_in(pad),.uio_out(dout),.uio_oe(oe));
    integer f,g,n,k;
    initial begin
        f=$fopen("sequence.txt","r");
        g=$fopen("levels.txt","w");
        n=0;
        while(!$feof(f)) begin
            k=$fscanf(f,"%b %h %h\n",live,ui,pad);
            if(k!=3) $fatal(1,"stimulus");
            #9;
            $fdisplay(g,"%h%h%h",uo,dout,oe);
            clk=1; #10; clk=0; #1; n=n+1;
        end
        $fclose(f); $fclose(g);
        $display("Reference samples %0d",n);
        $finish;
    end
endmodule
