// SPDX-License-Identifier: Apache-2.0
`timescale 1ns/1ps
module tb;
    reg [7:0] ui=0;
    reg ena=0, rst_n=0, clk=0;
    wire [7:0] uo, dout, oe;
    wire [7:0] pads=(dout & oe) | ~oe; // ideal pull-ups on released pins
    tt_um_haibara_ppe1_cplus dut(.ui_in(ui),.uo_out(uo),.uio_in(pads),
        .uio_out(dout),.uio_oe(oe),.ena(ena),.clk(clk),.rst_n(rst_n));
    reg [7:0] boot[0:8195];
    integer tick=0,n=0,k=0;
    reg [7:0] old_oe=0;
    task cycle(input [7:0] value);
        begin
            ui=value; #9; clk=1; #10; clk=0; #1; tick=tick+1;
        end
    endtask
    initial begin
        $readmemh("boot.hex",boot);
        $dumpfile("pins.vcd"); $dumpvars(0,ui,ena,rst_n,clk,uo,dout,oe,pads);
        repeat(6) cycle(0);
        ena=1; rst_n=1;
        repeat(6) cycle(0);
        if(uo!==8'h01) $fatal(1,"boot");
        for(k=0;k<8196;k=k+1) begin
            cycle(boot[k]); if(oe!==0) $fatal(1,"OE during upload");
        end
        if(uo!==8'h51) $fatal(1,"CRC");
        cycle(8'h40);
        while(tick<40000 && uo!==8'hc1) begin
            cycle(0);
            if((^oe)===1'bx || uo[5:4]!==0) $fatal(1,"boot or X error");
            if(oe!==0) begin
                if(n>=8 || oe!==(8'h01<<(n%4)) || (dout & oe)!==oe || old_oe!==0)
                    $fatal(1,"drive %h %h",oe,dout);
                $display("tick %d leased=%d PPE%0d drive   OE=%h data=%h pads=%h",tick,n/4,n%4,oe,dout,pads);
            end else if(old_oe!=0) begin
                $display("tick %d leased=%d PPE%0d release OE=%h data=%h pads=%h",tick,n/4,n%4,oe,dout,pads);
                if((dout & old_oe)!==old_oe || pads!==8'hff) $fatal(1,"unexpected release");
                n=n+1;
            end
            old_oe=oe;
        end
        if(n!=8 || uo!==8'hc1 || oe!==0) $fatal(1,"incomplete %d %h",n,uo);
        $display("PASS confirmed four held legacy releases and four held routed releases");
        $finish;
    end
endmodule
