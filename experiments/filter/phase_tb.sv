// SPDX-License-Identifier: Apache-2.0
`timescale 1ps/1ps
`default_nettype none
module phase_tb;
    reg clk = 0;
    always #10000 clk = ~clk;
    reg rst_n = 0;
    reg [3:0] raw = 0, mask = 0;
    reg [3:0] first, sync;
    always @(posedge clk) begin first <= raw; sync <= first; end
    wire [3:0] observed;
    ppe_sample_filter dut (.clk(clk),.rst_n(rst_n),.sampled(sync),
                           .enable(mask),.observed(observed));

    // Reference uses run lengths to qualify changes; implementation uses a
    // history vector and a held value. Compare exactly at engine observations.
    integer run_len[3:0], lane;
    reg [3:0] previous, ref_held;
    reg monitor = 0, polarity;
    integer pulses_seen, bypass_seen, raw_samples;
    always @(posedge clk) begin
        if (!rst_n) begin
            ref_held = 0;
            previous = 0;
            for (lane=0; lane<4; lane=lane+1) run_len[lane] = 0;
        end else begin
            for (lane=0; lane<4; lane=lane+1) begin
                if (previous[lane] == sync[lane]) run_len[lane] = run_len[lane]+1;
                else run_len[lane] = 1;
                previous[lane] = sync[lane];
                if (run_len[lane]>=4) ref_held[lane] = sync[lane];
                if (observed[lane] !== (mask[lane] ? ref_held[lane] : sync[lane]))
                    $fatal(1,"mismatch t=%0t lane=%0d",$time,lane);
            end
            if (monitor) begin
                if (sync[0] == polarity) raw_samples = raw_samples + 1;
                if (observed[0] == polarity) pulses_seen = pulses_seen + 1;
                if (observed[1] == polarity) bypass_seen = bypass_seen + 1;
            end
        end
    end

    integer phase, width, pol, cases = 0, passed = 0, suppressed = 0;
    integer bucket[0:100], expected;
    initial begin
        // First settle both synchronization flops, then release reset away
        // from the sample edge. Mask 1 applies filtering to lane 0 only.
        for (width=0;width<=100;width=width+1) bucket[width] = 0;
        repeat (4) @(negedge clk);
        rst_n=1; mask=1;
        for (pol=0;pol<2;pol=pol+1) begin
            polarity=pol;
            for (width=1;width<=100;width=width+1) begin
                for (phase=0;phase<20;phase=phase+1) begin
                    monitor=0;
                    raw[1:0]={2{~polarity}};
                    repeat(9) @(negedge clk);
                    raw_samples=0; pulses_seen=0; bypass_seen=0;
                    monitor=1;
                    // 0.5ns increments away from the integer-ns clock edges
                    // remove simulator scheduling ambiguity; the points span
                    // 20 equally spaced start phases across a 20 ns period.
                    #(500+1000*phase) raw[1:0]={2{polarity}};
                    #(width*1000) raw[1:0]={2{~polarity}};
                    repeat(9) @(negedge clk);
                    monitor=0;
                    expected = raw_samples>=4;
                    if ((pulses_seen!=0) != expected || raw_samples!=bypass_seen)
                        $fatal(1,"phase=%0d width=%0dns samples=%0d pulses=%0d bypass=%0d",phase,width,raw_samples,pulses_seen,bypass_seen);
                    if (expected) begin passed=passed+1; bucket[width]=bucket[width]+1; end
                    else suppressed=suppressed+1;
                    cases=cases+1;
                end
            end
        end
        // Additional per-lane toggles while changing the selected masks away
        // from active edges verify bypass and qualify continuously on all lanes.
        for (phase=0;phase<256;phase=phase+1) begin
            @(negedge clk); mask=phase[3:0]; raw=phase[7:4];
            repeat(phase%7) @(negedge clk);
        end
        rst_n=0; repeat(3) @(negedge clk); rst_n=1;
        raw=15; mask=15; repeat(10) @(negedge clk);
        if (observed!==15) $fatal;
        for (width=1;width<=60;width=width+1) if (bucket[width]!=0) $fatal;
        for (width=80;width<=100;width=width+1) if (bucket[width]!=40) $fatal;
        $display("PASS pulses=%0d passed=%0d suppressed=%0d mask_sequences=256",cases,passed,suppressed);
        $display("Accepted / 40 cases: 49 ns=%0d, 50 ns=%0d, 60 ns=%0d, 61 ns=%0d, 70 ns=%0d, 79 ns=%0d, 80 ns=%0d",
            bucket[49],bucket[50],bucket[60],bucket[61],bucket[70],bucket[79],bucket[80]);
        $finish;
    end
endmodule
