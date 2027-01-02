// SPDX-License-Identifier: Apache-2.0
// External pins only. A one-tick pulse on the neighboring input is timed from
// the first driven data bit. No forcing, hierarchy references or saved state.
`timescale 1ns/1ps
module edge_tb;
    reg [7:0] ui=0, external_in=0;
    reg ena=0, rst_n=0, clk=0;
    wire [7:0] uo, dout, oe;
    wire [7:0] pads = (dout & oe) | (external_in & ~oe);
    tt_um_haibara_ppe1_cplus dut(.ui_in(ui),.uo_out(uo),.uio_in(pads),
        .uio_out(dout),.uio_oe(oe),.ena(ena),.clk(clk),.rst_n(rst_n));
    reg [7:0] boot[0:8195];
    integer tick=0, n=0, width=0, lane=0, k=0;
    task cycle(input [7:0] value);
        begin
            ui=value; #9; clk=1; #10; clk=0; #1; tick=tick+1;
        end
    endtask
    initial begin
        $readmemh("boot.hex",boot);
        $dumpfile("public.vcd");
        $dumpvars(0,ui,external_in,ena,rst_n,clk,uo,dout,oe,pads);
        repeat(6) cycle(0);
        ena=1; rst_n=1;
        repeat(6) cycle(0);
        if(uo!==8'h01) $fatal(1,"quarantine");
        for(k=0;k<8196;k=k+1) begin
            cycle(boot[k]);
            if(oe!==0) $fatal(1,"pad enabled during upload");
        end
        if(uo!==8'h51) $fatal(1,"CPU CRC");
        cycle(8'h40);
        while(tick<100000 && uo!==8'hc1) begin
            external_in=0;
            if(n<12 && ((n%3==1 && width==1) || (n%3==2 && width==2)))
                external_in=2<<lane;
            cycle(0);
            if(uo[5:4]!==0 || (^oe)===1'bx) $fatal(1,"firmware or X error %h at %d",uo,tick);
            if(oe!==0) begin
                if(n>=12 || oe!==(8'h01<<lane) || (dout & oe)!==oe || (external_in&oe)!==0)
                    $fatal(1,"bad driver %h %h",oe,dout);
                width=width+1;
                $display("tick %0d PPE%0d case %0d active %0d input %02h data %02h OE %02h status %02h",tick,lane,n%3,width,external_in,dout,oe,uo);
            end else if(width!=0) begin
                $display("tick %0d PPE%0d case %0d width %0d status %02h released",tick,lane,n%3,width,uo);
                if(width!==3 || uo[3:2]!==2'b10) $fatal(1,"width or fault");
                n=n+1; lane=n/3; width=0;
            end
        end
        if(n!=12 || width!=0 || uo!==8'hc1 || oe!==0) $fatal(1,"incomplete run");
        ena=0; #2; if(oe!==0 || dout!==0 || uo!==0) $fatal(1,"deselect");
        $display("PASS witnessed twelve runs, three each on all four engines, tick %0d",tick);
        $finish;
    end
endmodule
