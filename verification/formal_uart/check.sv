// SPDX-License-Identifier: Apache-2.0
// Bound one 115200-baud 8N1 RX operation with a symbolic sender byte and timing.
`default_nettype none
module uart_frame_formal(input wire clk);
    localparam integer WORDS=`UART_WORDS;
    (* anyconst *) reg [7:0] payload;
    (* anyseq *) reg edge_region_level;
    reg [12:0] time_no=0;
    always @(posedge clk) if (time_no<5200) time_no<=time_no+1'b1;
    wire rst_n=time_no!=0;
    function automatic [15:0] image(input [5:0] addr);
        begin case(addr)
`include "uart_image.vh"
            default: image=0;
        endcase end
    endfunction
    reg cmd_valid;
    reg [3:0] cmd;
    reg [15:0] arg;
    always @* begin
        cmd_valid=1;cmd=0;arg=0;
        if(time_no==1) cmd=1;
        else if(time_no>=2 && time_no<WORDS+2) begin cmd=2;arg=image(time_no[5:0]-6'd2);end
        else if(time_no==WORDS+2) cmd=3;
        else if(time_no==WORDS+3) begin cmd=5;arg=WORDS;end
        else cmd_valid=0;
    end
    wire [7:0] out,oe,result;
    wire running,done,fault;
    // For any sequence of independent 425..443-clock bit lengths, bit i
    // is definitely present between the latest possible start i*443 and
    // earliest possible finish (i+1)*425. Between these stable interiors
    // the line is completely arbitrary, even if it changes every clock.
    localparam integer START_AT = WORDS+7+`ARM_TICKS;
    wire [12:0] elapsed=time_no-START_AT;
    reg line;
    integer i;
    always @* begin
        line=edge_region_level;
        if(time_no<START_AT) line=1;
        else begin
            if (elapsed<425) line=0;
            for(i=1;i<=8;i=i+1)
                if (elapsed>=i*443 && elapsed<(i+1)*425) line=payload[i-1];
            if (elapsed>=9*443 && elapsed<10*425) line=1;
            if (elapsed>=10*443 && elapsed<11*425) line=0;
        end
    end
    ppe_engine engine(.clk(clk),.rst_n(rst_n),.cmd(cmd),.arg(arg),.cmd_valid(cmd_valid),
                      .pin_in({6'b111111,line,1'b1}),.pin_out(out),.pin_oe(oe),
                      .result(result),.running(running),.done(done),.fault(fault));
    always @(posedge clk) if(rst_n) begin
        assert(oe==0 && !fault);
        if(done) assert(result==payload);
        if(time_no==START_AT+4450) begin
            assert(done && !running && result==payload);
            cover(done && payload==8'h5a);
        end
    end
endmodule
`default_nettype wire
