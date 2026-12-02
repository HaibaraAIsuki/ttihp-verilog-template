// SPDX-License-Identifier: Apache-2.0
// Exact production-compatible IR(4)+DR(8) scan from any of the sixteen states.
`default_nettype none
module jtag_scan_formal(input wire clk);
    localparam integer WORDS=`WORDS;
    (* anyconst *) reg [7:0] from_host, from_target;
    (* anyconst *) reg [3:0] initial_tap;
    (* anyseq *) reg [4:0] lag;
    always @* assume(lag <= `MAX_LAG);
    reg [10:0] n=0;
    always @(posedge clk) if (n<1550) n<=n+1'b1;
    wire rst_n=n!=0;
    function automatic [15:0] image(input[5:0] address);
        begin case(address)
`include "jtag_image.vh"
            default:image=0;
        endcase end
    endfunction
    reg cv;reg[3:0] cmd;reg[15:0] arg;
    always @* begin
        cv=1;cmd=0;arg=0;
        if(n==1)cmd=1;
        else if(n>=2 && n<WORDS+2)begin cmd=2;arg=image(n[5:0]-6'd2);end
        else if(n==WORDS+2)begin
            cmd=3;
`ifdef RAW_APERTURE
            if(`FILTERED)arg=16'h80;
`endif
        end
        else if(n==WORDS+3)begin cmd=4;arg={8'b0,from_host};end
        else if(n==WORDS+4)begin cmd=5;arg=WORDS;end
        else cv=0;
    end
    wire [7:0] out,oe,result;wire done,fault,running;
    reg tdo=1;
`ifdef RAW_APERTURE
    // Outside the promised pre-rising interval, TDO can change on every
    // clock. In particular the last bit need not survive Exit1-DR.
    (* anyseq *) reg chatter;
    reg raw_tdo,expected_shift;
    always @* begin
        raw_tdo=chatter;expected_shift=0;
`include "jtag_windows.vh"
    end
`else
    wire raw_tdo=tdo;
`endif
    ppe_engine e(.clk(clk),.rst_n(rst_n),.cmd_valid(cv),.cmd(cmd),.arg(arg),
                 .pin_in({4'b1111,raw_tdo,3'b111}),.pin_out(out),.pin_oe(oe),.result(result),
                 .done(done),.running(running),.fault(fault));
    // The fixture supplies idle-low TCK when released.
    wire tck=oe[0]&out[0],tms=out[1],tdi=out[2];
    localparam RST=0,IDLE=1,SD=2,CD=3,SHD=4,E1D=5,PD=6,E2D=7,UD=8,
               SI=9,CI=10,SHI=11,E1I=12,PI=13,E2I=14,UI=15;
    reg [3:0] tap;
    function automatic [3:0] next(input[3:0] s,input m);
        begin case(s)
            RST:next=m?RST:IDLE; IDLE:next=m?SD:IDLE; SD:next=m?SI:CD;
            CD:next=m?E1D:SHD; SHD:next=m?E1D:SHD; E1D:next=m?UD:PD;
            PD:next=m?E2D:PD; E2D:next=m?UD:SHD; UD:next=m?SD:IDLE;
            SI:next=m?RST:CI; CI:next=m?E1I:SHI; SHI:next=m?E1I:SHI;
            E1I:next=m?UI:PI; PI:next=m?E2I:PI; E2I:next=m?UI:SHI;
            UI:next=m?SD:IDLE;
        endcase end
    endfunction
    reg previous=0,seen_reset=0;reg[10:0] last=0;
    reg [3:0] ir_shift,ir_updated;
    reg [7:0] dr_shift,dr_updated;
    reg [4:0] ibits=0,dbits=0;
    reg [2:0] iupdates=0,dupdates=0;
    reg scheduled=0,next_tdo;reg[4:0] wait_left;
    wire answer=(tap==SHI)?ir_shift[0]:dr_shift[0];
    always @(posedge clk) begin
        if(!rst_n) begin tap<=initial_tap;previous<=0;end
        else begin
            previous<=tck;
            assert(!fault);
            assert(oe==0 || oe==7);
            if(tck!=previous)begin
                if(last!=0) assert(n-last>=25);
                last<=n;
            end
`ifdef RAW_APERTURE
            if(seen_reset)assert(expected_shift==(tck && !previous && tap==SHD));
`endif
            if(tck && !previous) begin
                tap<=next(tap,tms);
                if(next(tap,tms)==RST)begin
                    seen_reset<=1;ibits<=0;dbits<=0;iupdates<=0;dupdates<=0;
                end
                if(tap==CI)ir_shift<=1;
                if(tap==SHI)begin ir_shift<={tdi,ir_shift[3:1]};ibits<=ibits+1'b1;end
                if(tap==CD)dr_shift<=from_target;
                if(tap==SHD)begin dr_shift<={tdi,dr_shift[7:1]};dbits<=dbits+1'b1;end
            end
            if(previous && !tck)begin
                if(tap==UI) begin ir_updated<=ir_shift;iupdates<=iupdates+1'b1;end
                if(tap==UD) begin dr_updated<=dr_shift;dupdates<=dupdates+1'b1;end
            end
            if(previous && !tck && (tap==SHI || tap==SHD))begin
                assert(!scheduled);
                if(lag==0)tdo<=answer;
                else begin scheduled<=1;wait_left<=lag;next_tdo<=answer;end
            end else if(scheduled)begin
                if(wait_left==1)begin scheduled<=0;tdo<=next_tdo;end
                else wait_left<=wait_left-1'b1;
            end
            if(n==1530)begin
                assert(seen_reset && tap==IDLE && done && !fault && !running && oe==0);
                assert(iupdates==1 && dupdates==1 && ibits==4 && dbits==8);
                assert(ir_updated==2 && dr_updated==from_host && result==from_target);
                cover(done && initial_tap==PI && from_host!=from_target);
            end
        end
    end
endmodule
`default_nettype wire
