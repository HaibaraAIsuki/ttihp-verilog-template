// SPDX-License-Identifier: Apache-2.0
// The 4 ns input and output budgets use the same rising edge as the SDC.
`timescale 1ps/1ps
`default_nettype none
module pin_screen;
    parameter integer N = 176792;
    parameter integer EXPECT_RELEASES = 92;
    reg clk = 0;
    reg live;
    reg [7:0] ui, pads;
    wire [7:0] uo, dout, oe;
    wire [23:0] sample = {uo, dout, oe};
    tt_um_haibara_ppe1_cplus chip(.clk(clk), .ena(live), .rst_n(live),
        .ui_in(ui), .uo_out(uo), .uio_in(pads), .uio_out(dout), .uio_oe(oe));

    reg [40:0] vectors [0:N-1];
    reg [23:0] expected;
    reg window_open = 0, tracking = 0;
    reg [7:0] release_high = 0;
    integer bad = 0, late = 0, changed = 0, dropped = 0, releases = 0;
    integer i, j, high, inject;
    time launch, last_change = 0;
    integer worst = 0, event_index = 0;
    always @(uo or dout or oe) begin
        if (tracking) last_change = $time;
        if (window_open) begin
            changed = changed + 1;
            if(changed <= 5) $display("unstable %0d at %0t", i, $time);
        end
        if ((dout & release_high) !== release_high) begin
            dropped = dropped + 1;
            if(dropped <= 5) $display("release data lost %0d %h at %0t",i,release_high,$time);
        end
    end
    initial begin
        if (!$value$plusargs("HIGH=%d", high)) $fatal(1, "HIGH required");
        if (high != 9000 && high != 10000 && high != 11000) $fatal(1, "pulse");
        if (!$value$plusargs("INJECT=%d", inject)) inject=0;
        $readmemh("vectors.hex", vectors);
        {live, ui, pads} = vectors[0][40:24];
        #16000;
        if (sample !== vectors[0][23:0]) $fatal(1, "initial clamp");
        #4000;
        for (i=1; i<N; i=i+1) begin
            expected = vectors[i][23:0];
            if (inject && i==9007) expected[0]=~expected[0];
            // A known high value should persist over a high-to-released
            // cycle when both endpoint observations specify high data.
            release_high = vectors[i-1][7:0] & ~vectors[i][7:0] &
                           vectors[i-1][15:8] & vectors[i][15:8];
            for(j=0;j<8;j=j+1)
                if(release_high[j]) releases = releases+1;
            launch=$time;
            tracking=1;
            clk=1;
            #4000;
            {live, ui, pads} = vectors[i][40:24];
            #(high-4000);
            clk=0;
            #(16000-high);
            if (sample !== expected) begin
                if (bad<6) $display("sample %0d wanted=%h got=%h", i,expected,sample);
                bad=bad+1;
            end
            window_open=1;
            #3999;
            window_open=0;
            tracking=0;
            if (sample !== vectors[i][23:0]) late=late+1;
            if (last_change>launch && last_change-launch>worst) begin
                worst=last_change-launch;
                event_index=i;
            end
            release_high=0;
            if (bad > 12 || late > 12 || changed > 12 || dropped > 12)
                $fatal(1, "screen diverged");
            #1;
        end
        if (bad!=inject || late || changed || dropped || releases!=EXPECT_RELEASES)
            $fatal(1, "bad=%0d late=%0d changes=%0d dropped=%0d releases=%0d",bad,late,changed,dropped,releases);
        $display("PASS samples=%0d high_ps=%0d injected=%0d releases=%0d latest_ps=%0d index=%0d",N,high,inject,releases,worst,event_index);
        $finish;
    end
endmodule
`default_nettype wire
