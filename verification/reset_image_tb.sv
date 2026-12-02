// SPDX-License-Identifier: Apache-2.0
// A four-state public-pin smoke test for a freshly powered implementation.
// No hierarchical references, RAM preload, force, or simulator X substitution.
`timescale 1ns/1ps
module reset_image_tb;
    reg clk=0, rst_n=0, ena=1;
    reg [7:0] ui=9;
    wire [7:0] uo, data, oe;
    tt_um_haibara_ppe1 dut(.clk(clk), .rst_n(rst_n), .ena(ena), .ui_in(ui),
        .uio_in(8'hff), .uo_out(uo), .uio_out(data), .uio_oe(oe));
    always #10 clk=~clk;
    integer phases=0;
    task level(input [7:0] value);
        begin @(negedge clk); ui=value; repeat(4) @(posedge clk); end
    endtask
    task frame(input [3:0] cmd, input [15:0] arg);
        reg [23:0] bits;
        integer i;
        begin
            bits={4'h0,cmd,arg}; level(9); level(8);
            for(i=23;i>=0;i=i-1) begin
                level(8|(bits[i]<<2)); level(10|(bits[i]<<2));
            end
            level(8); level(9); repeat(5) @(negedge clk);
        end
    endtask
    function [15:0] crc(input [15:0] initial_crc,input [15:0] w);
        reg [15:0] c; integer i;
        begin c=initial_crc;
            for(i=15;i>=0;i=i-1) begin
                if(c[15]^w[i]) c=(c<<1)^16'h1021; else c=c<<1;
            end
            crc=c;
        end
    endfunction
    task status(input [7:0] v);
        if(uo!==v) $fatal(1,"phase %0d, expected status %h, observed %b",phases,v,uo);
    endtask
    task image(input integer words);
        integer i; reg[15:0] checksum,w;
        begin
            phases=phases+1; checksum=16'hffff;
            frame(1,0);status(8'ha0);
            for(i=0;i<words;i=i+1) begin
                w=(i==0 ? 16'h2111 : i==1 ? 16'h1063 : 16'h0000);
                checksum=crc(checksum,w); frame(2,w);status(8'ha0);
            end
            frame(13,checksum);status(8'ha0);frame(3,0);
            frame(5,words);status(8'ha1);
            if(oe!==1 || data!==1) $fatal(1,"image missing first active output");
            repeat(120) @(negedge clk); status(8'ha2);
            if(oe!==0) $fatal(1,"image did not release pins");
        end
    endtask
    initial begin
        repeat(6) @(negedge clk); rst_n=1; repeat(8) @(negedge clk);
        status(8'ha0);image(3);
        @(negedge clk); ena=0; repeat(3) @(negedge clk);ena=1;
        repeat(8) @(negedge clk);status(8'ha0);frame(5,3);status(8'ha4);
        image(17);image(256);
        $display("PASS 3 cold/reload images, CRC, 276 written words, execution and release");$finish;
    end
endmodule
