// FPGA-only synchronous transport driving the TT host pads.
// MOSI changes on falling edges, is stable for eight rising core edges
// before sampling, and stays stable for eight more. CS brackets one frame.
// SPDX-License-Identifier: Apache-2.0
`default_nettype none
module serial_master(
    input wire clk, reset, launch,
    input wire [23:0] frame,
    input wire [3:0] half_period, // fixture selects 1..15 core clocks
    input wire [4:0] frame_bits, // 1..24, useful for malformed-frame tests
    output reg cs_n, sclk, mosi,
    output reg finished,
    output wire busy
);
    reg [23:0] data;
    reg [4:0] bits_left;
    reg [3:0] tick;
    reg closing;
    assign busy = !cs_n;
    always @(posedge clk) begin
        finished <= 0;
        if (reset) begin
            cs_n <= 1;
            sclk <= 0;
            mosi <= 0;
            tick <= 0;
            closing <= 0;
            bits_left <= 0;
        end else if (!busy) begin
            if (launch) begin
                data <= frame;
                mosi <= frame[23];
                cs_n <= 0;
                sclk <= 0;
                bits_left <= frame_bits;
                tick <= 0;
                closing <= 0;
            end
        end else if (tick + 1'b1 == half_period) begin
            tick <= 0;
            if (closing) begin
                cs_n <= 1;
                finished <= 1;
            end else if (!sclk) begin
                sclk <= 1;
            end else begin
                sclk <= 0;
                data <= {data[22:0],1'b0};
                mosi <= data[22];
                bits_left <= bits_left - 1'b1;
                if (bits_left == 1) closing <= 1;
            end
        end else tick <= tick + 1'b1;
    end
endmodule
`default_nettype wire
