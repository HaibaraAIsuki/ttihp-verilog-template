// SPDX-License-Identifier: Apache-2.0
// A complete new transaction with no host commands after START.
`default_nettype none
module echo_formal(input wire clk);
    localparam integer WORDS=`WORDS, START=WORDS+7+31, LAST=`LAST;
    (* anyconst *) reg[7:0] payload, stale_host;
    (* anyseq *) reg chatter;
    reg[13:0] n=0;always @(posedge clk)if(n<LAST+6)n<=n+1'b1;
    function automatic[15:0] image(input[5:0] a);
        begin case(a)
`include "image.vh"
            default:image=0;
        endcase end
    endfunction
    reg cv;reg[3:0]cmd;reg[15:0]arg;
    always @*begin
        cv=1;cmd=0;arg=0;
        if(n==1)cmd=1;
        else if(n>=2 && n<WORDS+2)begin cmd=2;arg=image(n[5:0]-6'd2);end
        else if(n==WORDS+2)cmd=3;
        else if(n==WORDS+3)begin cmd=4;arg=stale_host;end
        else if(n==WORDS+4)begin cmd=5;arg=WORDS;end
        else cv=0;
    end
    wire[13:0] age=n-START;integer i;reg rx;
    always @*begin
        rx=chatter;
        if(`ABSENT || n<START)rx=1;
        else begin
            if(age<425)rx=0;
            for(i=1;i<=8;i=i+1)
                if(age>=i*443 && age<(i+1)*425)rx=payload[i-1];
            if(age>=9*443 && age<10*425)rx=!`BAD_STOP;
        end
    end
    wire[7:0] out,oe,result;wire running,done,fault;
    ppe_engine e(.clk(clk),.rst_n(n!=0),.cmd_valid(cv),.cmd(cmd),.arg(arg),
       .pin_in({6'b111111,rx,1'b1}),.pin_out(out),.pin_oe(oe),
       .result(result),.running(running),.done(done),.fault(fault));
    wire tx=!oe[0]||out[0];
    reg started=0; reg[13:0] first_tx=0;
    wire[13:0] off=n-first_tx;
    localparam integer RATE=434; // nominal 115200 baud at 50 MHz
    reg expected;integer j;
    always @*begin
        expected=1;
        if(off<RATE)expected=0;
        for(j=1;j<=8;j=j+1)
            if(off>=j*RATE && off<(j+1)*RATE)expected=payload[j-1];
    end
    always @(posedge clk)if(n!=0)begin
        assert((oe&8'hfe)==0);
        if(!(`ABSENT || `BAD_STOP || `LEGACY))begin
            assert(!fault);
            if(!started && !tx)begin
                assert(running && n>=START+9*443 && n<=START+10*425);
                started<=1;first_tx<=n;
            end
            if(started && off<RATE*10)begin assert(oe[0] && tx==expected);end
            if(started && off>=RATE*10)assert(tx);
            if(done)assert(started && off>=RATE*10 && result==payload && oe==0);
            if(n==LAST)begin
                assert(done && started && !running && result==payload);
                cover(done && payload==8'h69 && stale_host==8'h96);
            end
        end else begin
            assert(tx && !done);
            if(n==LAST)begin assert(fault && !running && oe==0);cover(fault);end
        end
    end
endmodule
`default_nettype wire
