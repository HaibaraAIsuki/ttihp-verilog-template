// SPDX-License-Identifier: Apache-2.0
`default_nettype none
// Qualification runs AFTER the two synchronization flops. Output selection
// is independent per lane. Keep the first synchronizer stage private to the
// second stage. The electronics and MTBF of physical pads are outside this RTL.
module ppe_sample_filter (
    input wire clk, rst_n,
    input wire [3:0] sampled,
    input wire [3:0] enable,
    output wire [3:0] observed
);
    reg [3:0] old1, old2, old3, held;
    wire [3:0] all_high = sampled & old1 & old2 & old3;
    wire [3:0] all_low = ~(sampled | old1 | old2 | old3);
    wire [3:0] qualified = all_high | (held & ~all_low);
    assign observed = (sampled & ~enable) | (qualified & enable);
    always @(posedge clk) begin
        if (!rst_n) begin
            old1 <= 0;
            old2 <= 0;
            old3 <= 0;
            held <= 0;
        end else begin
            old1 <= sampled;
            old2 <= old1;
            old3 <= old2;
            held <= qualified;
        end
    end
endmodule
`default_nettype wire
