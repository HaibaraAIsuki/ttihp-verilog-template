// Timed external peer for testing. Only resolved pin values cross the DUT
// boundary. The host supplies independent expected timing and device data.
// SPDX-License-Identifier: Apache-2.0
`default_nettype none
module peer(
    input wire clk, reset, clear, append, fire,
    input wire [23:0] instruction,
    input wire [3:0] pins, device_oe,
    input wire [3:0] idle_drive, idle_value,
    output reg [3:0] drive, value,
    output reg active, failed,
    output wire [7:0] pc_out,
    output reg [7:0] length
);
    // The compiler bounds scripts to 128 words including HALT.
    (* ram_style = "distributed" *) reg [23:0] mem [0:127];
    reg [7:0] pc;
    reg [19:0] timer;
    assign pc_out = pc;
    wire [23:0] instr = mem[pc[6:0]];
    wire [3:0] mask = instr[7:4];
    wire [3:0] wanted = instr[3:0];
    wire [3:0] observed = instr[23:20] == 4 ? device_oe : pins;
    wire match = ((observed ^ wanted) & mask) == 0;
    always @(posedge clk) begin
        if (reset || clear) begin
            length <= 0;
            pc <= 0;
            active <= 0;
            failed <= 0;
            timer <= 0;
            drive <= idle_drive;
            value <= idle_value;
        end else if (append) begin
            if (!active && length < 128) begin
                mem[length[6:0]] <= instruction;
                length <= length + 1'b1;
            end else failed <= 1;
        end else if (fire) begin
            pc <= 0;
            timer <= 0;
            active <= length != 0;
            failed <= 0;
            drive <= idle_drive;
            value <= idle_value;
        end else if (active) begin
            if (pc >= length) begin
                failed <= 1;
                active <= 0;
            end else case (instr[23:20])
                0: active <= 0;
                1: begin
                    drive <= mask;
                    value <= wanted;
                    pc <= pc + 1'b1;
                end
                2: begin
                    if (timer == instr[19:0]) begin
                        pc <= pc + 1'b1;
                        timer <= 0;
                    end else timer <= timer + 1'b1;
                end
                3, 4: begin // resolved value, or active driver mask
                    if (match) begin
                        pc <= pc + 1'b1;
                        timer <= 0;
                    end else if (timer == 20'h1ffff) begin
                        failed <= 1;
                        active <= 0;
                    end else timer <= timer + 1'b1;
                end
                default: begin
                    failed <= 1;
                    active <= 0;
                end
            endcase
        end
    end
endmodule
`default_nettype wire
