// SPDX-License-Identifier: Apache-2.0
`default_nettype none
module filter_formal(input wire clk, rst_n, input wire [3:0] sampled, enable);
    wire [3:0] observed;
    ppe_sample_filter dut (.clk(clk), .rst_n(rst_n), .sampled(sampled),
                           .enable(enable), .observed(observed));
    // Reference counts consecutive samples of the opposite polarity. An
    // arbitrary lane is sufficient because there are no cross-lane terms.
    (* anyconst *) reg [1:0] lane;
    reg [1:0] disagreements;
    reg held, valid = 0;
    wire value = sampled[lane];
    wire enough = disagreements == 3 && value != held;
    wire expected = enough ? value : held;
    always @(posedge clk) begin
        if (!valid) assume(!rst_n);
        if (!rst_n) begin
            disagreements <= 0;
            held <= 0;
            valid <= 1;
        end else if (value == held || enough) begin
            disagreements <= 0;
            held <= value;
        end else
            disagreements <= disagreements+1'b1;
        if (valid) begin
            assert(observed[lane] == (enable[lane] ? expected : value));
            cover(enable[lane] && enough && value);
            cover(enable[lane] && enough && !value);
            cover(enable[lane] && disagreements == 2 && value == held);
        end
    end
endmodule
`default_nettype wire
