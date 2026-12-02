// FPGA-only, externally powered, single-drop standard-speed 1-Wire ROM device.
// All command and data slots are recognized from the resolved DQ wire.
// SPDX-License-Identifier: Apache-2.0
`default_nettype none
module onewire_target(input wire clk, reset, selected, clear, dq,
    input wire [3:0] write_reg, input wire write, input wire [23:0] arg,
    output reg pull_low, output wire [31:0] state_word);
    localparam IDLE=0, RESET_LOW=1, PRES_DELAY=2, PRES_LOW=3,
               WAIT_CMD=4, CMD_SLOT=5, CMD_END=6, WAIT_READ=7, READ_SLOT=8,
               COMPLETE=9, BAD_CMD=10;
    reg [3:0] state;
    reg [15:0] ticks, presence_delay, presence_length, read_delay;
    reg [63:0] rom;
    reg [7:0] command;
    reg [2:0] ci;
    reg [6:0] ri;
    reg prev, saw_reset;
    wire falling=prev && !dq;
    assign state_word={4'h1,state,saw_reset,ri,command,8'b0};
    always @(posedge clk) begin
        prev<=dq;
        if(write) begin
            case(write_reg)
                3: rom[23:0]<=arg;
                4: rom[47:24]<=arg;
                5: rom[63:48]<=arg[15:0];
                6: presence_delay<=arg[15:0];
                7: presence_length<=arg[15:0];
                8: read_delay<=arg[15:0];
                default: begin end
            endcase
        end
        if(reset || clear || !selected) begin
            state<=IDLE;
            ticks<=0;
            ci<=0;
            ri<=0;
            command<=0;
            pull_low<=0;
            saw_reset<=0;
            if(reset || clear) begin
                presence_delay<=1500;
                presence_length<=5000;
                read_delay<=50;
            end
        end else case(state)
            IDLE: if(falling) begin state<=RESET_LOW; ticks<=1; end
            RESET_LOW: if(dq) begin
                if(ticks>=24000) begin state<=PRES_DELAY; ticks<=0; saw_reset<=1; end
                else state<=IDLE;
            end else if(!(&ticks)) ticks<=ticks+1'b1;
            PRES_DELAY: if(ticks>=presence_delay) begin
                ticks<=0; pull_low<=1; state<=PRES_LOW;
            end else ticks<=ticks+1'b1;
            PRES_LOW: if(ticks>=presence_length) begin
                ticks<=0; pull_low<=0; state<=WAIT_CMD;
            end else ticks<=ticks+1'b1;
            WAIT_CMD: if(falling) begin ticks<=1; state<=CMD_SLOT; end
            CMD_SLOT: if(ticks==750) begin
                command<={dq,command[7:1]};
                state<=CMD_END;
            end else ticks<=ticks+1'b1;
            CMD_END: if(dq) begin
                if(ci==7) begin
                    if(command==8'h33) state<=WAIT_READ;
                    else state<=BAD_CMD;
                end else begin ci<=ci+1'b1; state<=WAIT_CMD; end
            end
            WAIT_READ: if(falling) begin ticks<=1; state<=READ_SLOT; end
            READ_SLOT: begin
                ticks<=ticks+1'b1;
                if(ticks==read_delay && !rom[ri[5:0]]) pull_low<=1;
                if(ticks==2350) pull_low<=0;
                if(ticks==2900) begin
                    ri<=ri+1'b1;
                    state<=ri==63 ? COMPLETE : WAIT_READ;
                end
            end
            default: pull_low<=0;
        endcase
    end
endmodule
`default_nettype wire
