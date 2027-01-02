// SPDX-License-Identifier: Apache-2.0
`timescale 1ns/1ps
module check;
    reg clk=0;
    wire [5:0] raw;
    board b(.clk(clk),.monitor(raw),.passive(18'b0));
    integer f,k,res,count=0;
    reg [7:0] pin,pad;
    reg valid;
    reg [23:0] expected;
    reg [127:0] message;
    initial begin
        f=$fopen("sequence.txt","r");
        k=$fopen("levels.txt","r");
        if ($test$plusargs("corrupt")) begin
            #1; b.cmd[8][2]=!b.cmd[8][2];
        end
        while(!b.done && count<200000) begin
            #9;
            if(b.started) begin
                res=$fscanf(f,"%b %h %h\n",valid,pin,pad);
                if(res!=3 || {valid,pin,pad}!=={b.live,b.ui,b.active[39:32]}) $fatal(1,"stimulus %d",count);
                res=$fscanf(k,"%h\n",expected);
                if(res!=1 || expected!==b.observed) $fatal(1,"sample %d want=%h obs=%h",count,expected,b.observed);
                count=count+1;
            end
            clk=1; #10;clk=0;#1;
        end
        if(!$feof(f) || !$feof(k) || !b.done || count!==176792 || b.cycles!==count) $fatal(1,"count");
        if(b.controls!==4095 || b.finished!==4095 || b.boot!==98352) $fatal(1,"coverage");
        if(b.failed!==($test$plusargs("corrupt") ? 1:0)) $fatal(1,"failed %h",b.failed);
        message=b.message;
        if(raw!==6'bzzzzzz) $fatal(1,"must start released");
        for(count=0;count<32;count=count+1) begin
            b.scan={8'd64,count[4:0],1'b1,17'b0};#1;
            if(raw!=={count==0,1'b1,message[4*count+:4]}) $fatal(1,"readout %d",count);
        end
        b.scan=31'h40000000; #1; if(raw!==6'bzzzzzz) $fatal(1,"must end released");
        $display("SIM PASS monitor=%032h",message);
        $finish;
    end
endmodule
