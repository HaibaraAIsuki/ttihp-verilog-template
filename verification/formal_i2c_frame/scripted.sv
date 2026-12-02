// SPDX-License-Identifier: Apache-2.0
`default_nettype none
module i2c_scripted(input wire clk);
    localparam integer WORDS=`WORDS, LEN=`LENGTH, START=WORDS+5;
    (* anyconst *)reg[15:0] symbol;
    reg[15:0] n=0;
    always @(posedge clk)if(n<START+LEN+5)n<=n+1'b1;
    wire rst_n=n!=0;
    function automatic[15:0] image(input[5:0] a);
        begin case(a)
`include "image.vh"
            default:image=0;
        endcase end
    endfunction
    reg cv;reg[3:0] cmd;reg[15:0] arg;
    always @* begin
        cv=1;cmd=0;arg=0;
        if(n==1)cmd=1;
        else if(n>=2 && n<WORDS+2)begin cmd=2;arg=image(n[5:0]-6'd2);end
        else if(n==WORDS+2)begin cmd=3;arg=`FILTER?16'h33:16'h03;end
        else if(n==WORDS+3)begin cmd=4;arg=symbol[7:0];end
        else if(n==WORDS+4)begin cmd=5;arg=WORDS;end
        else cv=0;
    end
    wire [15:0] t=n-START;
    (* anyseq *)reg changing; reg slop;
    reg [34:0] reference;
    always @* begin
        reference={8'hff,27'b0};slop=0;
`include "wave.vh"
    end
    wire [7:0] peer={reference[34:29],(slop?changing:reference[28]),reference[27]}, oe,out,result;
    wire running,done,fault;
    ppe_engine e(.clk(clk),.rst_n(rst_n),.cmd_valid(cv),.cmd(cmd),.arg(arg),
        .pin_in((out|~oe)&peer),.pin_out(out),.pin_oe(oe),.running(running),
        .done(done),.fault(fault),.result(result));
    always @(posedge clk)if(n>=START && t<LEN)begin
        assert({fault,done,running,result,oe,out}==reference[26:0]);
        if(t==LEN-1)cover((done||fault) && symbol==16'h7ac5);
    end
endmodule
`default_nettype wire
