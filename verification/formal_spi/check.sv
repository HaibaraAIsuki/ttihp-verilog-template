// SPDX-License-Identifier: Apache-2.0
// Full v3 engine, exact assembled program, independent SPI peripheral and pins.
`default_nettype none
module spi_transfer_formal(input wire clk);
    localparam integer MODE = `SPI_MODE;
    localparam CPOL = (MODE >> 1) & 1, CPHA = MODE & 1;
    localparam integer WORDS = `SPI_WORDS;
    (* anyconst *) reg [7:0] master_byte, reply;
    (* anyseq *) reg [4:0] launch_lag;
    always @* assume(launch_lag <= `LAG_MAX);

    reg [9:0] clock_no = 0;
    always @(posedge clk) if (clock_no != 10'd550) clock_no <= clock_no+1'b1;
    wire rst_n = clock_no != 0;
    function automatic [15:0] image(input [5:0] address);
        begin case (address)
`include "spi_image.vh"
            default: image=0;
        endcase end
    endfunction
    reg valid;
    reg [3:0] cmd;
    reg [15:0] arg;
    always @* begin
        valid=1;cmd=0;arg=0;
        if (clock_no==1) cmd=1;
        else if (clock_no >= 2 && clock_no < WORDS+2) begin
            cmd=2; arg=image(clock_no[5:0]-6'd2);
        end else if (clock_no==WORDS+2) cmd=3;
        else if (clock_no==WORDS+3) begin cmd=4;arg={8'b0,master_byte}; end
        else if (clock_no==WORDS+4) begin cmd=5;arg=WORDS; end
        else valid=0;
    end

    wire [7:0] out,oe,result;
    wire running,done,fault;
    reg miso = 1;
    wire [7:0] pins = ((out & oe) | ~oe) & {5'b11111,miso,2'b11};
    ppe_engine engine(.clk(clk),.rst_n(rst_n),.cmd_valid(valid),.cmd(cmd),.arg(arg),
                      .pin_in(pins),.pin_out(out),.pin_oe(oe),.result(result),
                      .running(running),.done(done),.fault(fault));

    wire cs=oe[3] ? out[3] : 1'b1;
    wire sck=oe[0] ? out[0] : CPOL;
    reg prev_cs=1, prev_sck=CPOL;
    wire select=prev_cs && !cs, deselect=!prev_cs && cs;
    wire clock_edge=!cs && (sck!=prev_sck);
    wire leading=sck!=CPOL;
    wire sample_bit=clock_edge && (leading != CPHA);
    wire launch_edge=clock_edge && !sample_bit;
    reg [4:0] edges=0;
    reg [3:0] received=0,launched=0;
    reg [7:0] incoming=0;
    reg [9:0] last_edge=0;
    reg sent=0, finished=0, saw_max_lag=0;
    reg scheduled=0, next_miso=0;
    reg [4:0] remaining=0;
    wire launch=(select && !CPHA || launch_edge) && launched<8;
    wire next_bit=reply[3'd7-launched[2:0]];
    always @(posedge clk) begin
        prev_cs<=rst_n ? cs : 1'b1;prev_sck<=rst_n ? sck : CPOL;
        if (rst_n) begin
            assert(!fault);
            assert((oe & 8'hf4)==0);
            if (select) begin
                assert(!sent && sck==CPOL);
                sent<=1;
            end
            if (clock_edge) begin
                assert(sent && !finished && edges<16);
                if (edges!=0) assert(clock_no-last_edge==25);
                edges<=edges+1'b1;
                last_edge<=clock_no;
            end
            if (sample_bit) begin
                assert(oe[1] && received<8);
                incoming<={incoming[6:0],out[1]};
                received<=received+1'b1;
            end
            if (launch) begin
                assert(!scheduled);
                launched<=launched+1'b1;
                if (launch_lag==`LAG_MAX) saw_max_lag<=1;
                if (launch_lag==0) miso<=next_bit;
                else begin scheduled<=1;remaining<=launch_lag;next_miso<=next_bit;end
            end else if (scheduled) begin
                if (remaining==1) begin miso<=next_miso; scheduled<=0; end
                else remaining<=remaining-1'b1;
            end
            if (deselect) begin
                assert(sent && !finished && sck==CPOL);
                assert(received==8 && launched==8 && edges==16 && incoming==master_byte);
                finished<=1;
            end
            if (clock_no==545) begin
                assert(finished && !running && done && !fault);
                assert(result==reply && oe==0);
                cover(done && finished && master_byte!=reply && saw_max_lag);
            end
        end
    end
endmodule
`default_nettype wire
