// SPDX-License-Identifier: Apache-2.0
// Read the FPGA fixture strictly through its 8-bit report port.
`timescale 1ns/1ps
module tb;
    reg clk=0;
    reg [7:0] ui=0;
    wire [7:0] uo;
    tri [7:0] uio;
    board fixture(.clk(clk),.ui(ui),.uo(uo),.uio(uio));
    always #10 clk=!clk;
    task send(input [5:0] code);
        begin
            @(negedge clk);
            ui={1'b0,code[5:3],1'b1,code[2:0]};
            repeat(5) @(negedge clk);
            ui[7]=1;
            repeat(6) @(negedge clk);
            ui[7]=0;
            repeat(5) @(negedge clk);
        end
    endtask
    integer t,p,k,lower,upper,cycles;
    initial begin
        if(!$value$plusargs("lower=%d",lower))lower=0;
        if(!$value$plusargs("upper=%d",upper))upper=31;
        repeat(10) @(negedge clk);
        if(uo!==8'hzz || uio!==8'hzz)$fatal(1,"initial park");
        send('h35);send('h0e);send('h29);send('h13);
        if(uo!==8'ha6)$fatal(1,"link");
        for(t=lower;t<=upper;t=t+1)begin
            send('h31);
            if(uo!==8'h91)$fatal(1,"command");
            send(t);
            cycles=0;
            while(uo===8'hd1 && cycles<112000)begin
                @(negedge clk);cycles=cycles+1;
                if(uio[3:0]!==4'hz)$fatal(1,"contact conflict");
            end
            if(uo!==8'hb6 || uio!==8'hzz)$fatal(1,"missing result");
            $write("DATA %02d ",t);
            for(p=0;p<4;p=p+1)begin
                send(32+p);
                if(uo!==(8'he0+p))$fatal(1,"page");
                for(k=0;k<32;k=k+1)begin
                    send(k);$write("%02x",uo);
                    if((^uo)===1'bx)$fatal(1,"undriven report");
                end
            end
            $display("");
        end
        send('h3e);
        if(uo!==8'hzz || uio!==8'hzz)$fatal(1,"fixture park");
        $display("SIM PASS");$finish;
    end
endmodule
