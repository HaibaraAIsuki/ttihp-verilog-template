// SPDX-License-Identifier: Apache-2.0
// ACZ702-only regression harness. Six dedicated unidirectional observer
// pins, no bidirectional connections. One unmodified PPE-1 top. No ROM
// data from the checker is used as a substitute for a DUT response.
`default_nettype none
module board(input wire clk, output wire [5:0] monitor, input wire [17:0] passive);
    // Keep every other existing bench contact as a real input. Unused
    // package pins may load the Pi's weak idle bias. No connection to DUT.
    (* keep = 1 *) reg [17:0] contact_sample;
    always @(posedge clk) contact_sample <= passive;
    (* ram_style = "block" *) reg [63:0] cmd[0:4095];
    (* ram_style = "block" *) reg [3:0] nib[0:131071];
    initial begin
        $readmemh("table.hex",cmd);
        $readmemh("boot.hex",nib);
    end
    reg [63:0] pending;
    reg [43:0] active=0;
    reg [15:0] left=0;
    reg [11:0] ptr=0;
    reg [16:0] boot=0;
    reg [3:0] val;
    reg primed=0, started=0, done=0;
    (* KEEP="TRUE", DONT_TOUCH="TRUE" *) reg live=0;
    wire closing=started && left==1 && active[42];
    wire final_word=closing && active[43];
    wire take=primed && !done && !final_word && left<=1;
    wire [11:0] next_ptr=ptr+take;
    wire load_nib=(take ? pending[40] : active[40]) && !done && !final_word;
    wire [7:0] ui={active[31:28], active[40] ? val : active[27:24]};
    wire [7:0] uo,dout,oe;
    tt_um_haibara_ppe1_cplus dut(.clk(clk),.rst_n(live),.ena(live),
        .ui_in(ui),.uio_in(active[39:32]),.uo_out(uo),.uio_out(dout),.uio_oe(oe));
    reg [11:0] current=1,finished=0,failed=0,controls=0;
    reg [19:0] cycles=0;
    reg [31:0] digest=32'h11aa9988;
    wire [23:0] observed={uo,dout,oe};
    wire [23:0] expected=active[23:0];
    reg [30:0] scan=0;
    wire [127:0] message={8'h5a,digest,cycles,3'd0,boot,failed,finished,controls,12'hb61};
    assign monitor=done && scan[29] && !scan[30] ? {scan[22:18]==0,scan[17],message[4*scan[22:18]+:4]} : 6'bz;
    always @(posedge clk) begin
        primed<=1;
        pending<=cmd[next_ptr];
        ptr<=next_ptr;
        if(load_nib) begin
            val<=nib[boot];boot<=boot+1'b1;
        end
        if(done && !scan[30]) scan<=scan+1'b1;
        if(final_word) begin
            live<=0;
            done<=1;
            started<=0;
        end else if(take) begin
            active<=pending[43:0];
            live<=pending[41];
            left<=pending[63:48];
            started<=1;
        end else if(started) left<=left-1'b1;
        if(started) begin
            cycles<=cycles+1'b1;
            digest<={digest[25:0],digest[31:26]}^{ui,observed};
            if(observed!=expected) failed<=failed|current;
            if(closing) begin
                finished<=finished|current;
                if(observed!=(expected^24'h010000)) controls<=controls|current;
                current<=current<<1;
            end
        end
    end
endmodule
`default_nettype wire
