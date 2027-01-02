// SPDX-License-Identifier: Apache-2.0
`timescale 1ns/1ps
module demo;
    reg clk=0,ena=0,rst_n=0;
    reg [7:0] ui=0,image[0:32783];
    wire [7:0] uo,out,oe;
    tt_um_haibara_ppe1_cplus chip(.clk(clk),.rst_n(rst_n),.ena(ena),.ui_in(ui),.uio_in(8'b0),
         .uo_out(uo),.uio_out(out),.uio_oe(oe));
    integer i,j,t;
    wire [31:0] readback=chip.soc.scratch.data0.words[0];
    wire [31:0] normal=chip.soc.scratch.data0.words[1],unmapped=chip.soc.scratch.data0.words[2];
    task step(input [7:0] b); begin
        ui=b;#9;clk=1;#10;clk=0;#1;t=t+1;
    end endtask
    always @(posedge clk) if(chip.soc.issue && chip.soc.a>=4096)
        $display("case=%0d tick=%0d request=%h be=%h data=%h trap=%b bad=%b",i,t,chip.soc.a,chip.soc.strb,chip.soc.d,chip.soc.trap[0],chip.soc.bad);
    initial begin
        $readmemh("demo.hex",image);
        for(i=0;i<4;i=i+1) begin
            t=0; ena=0;rst_n=0; repeat(6) step(0);
            ena=1;rst_n=1;repeat(6) step(0);
            if(uo!==8'h01) $fatal(1,"reset quarantine");
            for(j=0;j<8196;j=j+1) step(image[i*8196+j]);
            if(uo!==8'h51) $fatal(1,"boot");
            step(8'h40); repeat(130) step(0);
            if(i==0) begin
                $display("legal 0x4014 written=1 readback=%h wide=%b UO=%h",readback,chip.soc.wide,uo);
                if(uo!==8'hc1) $fatal(1,"boot test did not finish");
                if(readback!==32'd1 || chip.soc.wide!==2'b11) $fatal(1,"legal wide write mismatch");
            end
            if(i==1) begin
                $display("load 0x4040=%h load 0x1840=%h bad=%b UO=%h",normal,unmapped,chip.soc.bad,uo);
                if(normal!==32'h20000 || unmapped!==normal || uo!==8'he1) $fatal(1,"out of range");
            end
            if(i>=2) begin
                $display("unaligned store case=%0d trap=%b wide=%b finished=%b UO=%h",i,chip.soc.trap[0],chip.soc.wide,chip.soc.finished[0],uo);
                if(uo!==8'hd0 || chip.soc.wide!==2'b0) $fatal(1,"unaligned mode");
                if(chip.soc.finished!==2'b0) $fatal(1,"unaligned finish");
            end
        end
        $display("PASS all four characterization cases");
        $finish;
    end
endmodule
