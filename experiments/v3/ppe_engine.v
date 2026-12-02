/*
 * PPE-1 experimental third revision
 * SPDX-License-Identifier: Apache-2.0
 */
`default_nettype none
module ppe_engine (
    input wire clk,
    input wire rst_n,
    input wire cmd_valid,
    input wire [3:0] cmd,
    input wire [15:0] arg,
    input wire [7:0] pin_in,
    output wire [7:0] pin_out,
    output wire [7:0] pin_oe,
    output reg [7:0] result,
    output reg running,
    output reg done,
    output reg fault,
    output wire [7:0] fifo_status,
    output wire [7:0] fifo_head
);
    localparam C_NOP = 4'h0, C_CLEAR = 4'h1, C_APPEND = 4'h2,
               C_CONFIG = 4'h3, C_DATA = 4'h4, C_START = 4'h5,
               C_ABORT = 4'h6, C_READ = 4'h7,
               C_TXPUSH = 4'h8, C_RXPOP = 4'h9;
    localparam I_END = 4'h0, I_DELAY = 4'h1, I_DRIVE = 4'h2,
               I_WAIT = 4'h3, I_SAMPLE = 4'h4, I_TXBIT = 4'h5,
               I_COUNT = 4'h6, I_LOOP = 4'h7, I_EXPECT = 4'h8,
               I_JUMP = 4'h9, I_TXLOAD = 4'ha, I_CALL = 4'hb, I_RET = 4'hc,
               I_BRPIN = 4'hd, I_FAIL = 4'he, I_QUEUE = 4'hf;

    // length is the validity frontier. Only words previously appended after
    // the latest reset/CLEAR may retire. The RAM needs no reset circuitry.
    reg [15:0] memory [0:63];
    reg [6:0] length, pc;
    reg [5:0] return_pc;
    reg link_valid;
    wire [6:0] next_pc = pc + 1'b1;
    reg [11:0] elapsed;
    reg [3:0] open_drain;
    reg [7:0] staged_tx, tx, rx, count;
    reg [3:0] drive_value, drive_enable;
    assign pin_out = {4'b0000, drive_value};
    assign pin_oe = {4'b0000, drive_enable};

    wire [15:0] insn = memory[pc[5:0]];
    wire [3:0] op = insn[15:12];
    wire [11:0] imm = insn[11:0];
    wire [3:0] mask = insn[11:8];
    wire [3:0] value = insn[7:4];
    wire [3:0] enable = insn[3:0];
    wire [1:0] lane = insn[1:0];
    wire direction = insn[2];
    wire [5:0] target_pc = insn[5:0];
    wire [7:0] count_value = insn[7:0];
    wire [1:0] wait_lane = insn[11:10];
    wire wait_level = insn[9];
    wire [8:0] wait_limit = insn[8:0];
    wire tx_bit = direction ? tx[7] : tx[0];

    (* ASYNC_REG = "TRUE" *) reg [3:0] first, sampled;
    always @(posedge clk) begin
        first <= pin_in[3:0];
        sampled <= first;
    end
    wire _unused = &{1'b0, pin_in[7:4]};

    // READ and NOP can coincide with any instruction without stalling pins.
    // Qualified stream commands do not stall the executor. The host and
    // engine each see the FIFO state from before the active edge.
    reg [1:0] tx_count, rx_count;
    reg tx_rd, rx_rd;
    reg [7:0] tx_a, tx_b, rx_a, rx_b;
    wire tx_ready = tx_count != 2;
    wire rx_valid = rx_count != 0;
    wire [7:0] tx_head = tx_rd ? tx_b : tx_a;
    assign fifo_head = !rx_valid ? 8'h00 : (rx_rd ? rx_b : rx_a);
    assign fifo_status = {2'b00, tx_count, rx_count, tx_ready, rx_valid};
    wire tx_push = rst_n && !fault && cmd_valid && cmd == C_TXPUSH &&
                   arg[15:8] == 0 && tx_ready;
    wire rx_pop = rst_n && !fault && cmd_valid && cmd == C_RXPOP &&
                  arg == 0 && rx_valid;
    wire host_action = cmd_valid && cmd != C_NOP && cmd != C_READ && !tx_push && !rx_pop;
    wire clearing = cmd_valid && cmd == C_CLEAR;
    wire append_ok = rst_n && !fault && !running && cmd_valid &&
                     cmd == C_APPEND && length < 7'd64;
    always @(posedge clk) begin
        if (append_ok)
            memory[length[5:0]] <= arg;
    end

    wire execute_queue = rst_n && !fault && !host_action && running &&
                         pc < length && op == I_QUEUE;
    wire queue_ready = imm[11] ? (rx_count != 2) : (tx_count != 0);
    wire queue_forever = imm[10:0] == 11'h7ff;
    wire queue_expired = !queue_forever && elapsed == {1'b0, imm[10:0]};
    wire tx_get = execute_queue && !imm[11] && queue_ready;
    wire rx_put = execute_queue && imm[11] && queue_ready;

    // With two entries, the next write address is read address + occupancy
    // modulo two. Invalid storage contents are never reported as queued data.
    always @(posedge clk) begin
        if (!rst_n || clearing) begin
            tx_count <= 0;
            rx_count <= 0;
            tx_rd <= 0;
            rx_rd <= 0;
        end else begin
            if (tx_push) begin
                if (tx_rd ^ tx_count[0]) tx_b <= arg[7:0];
                else tx_a <= arg[7:0];
            end
            if (rx_put) begin
                if (rx_rd ^ rx_count[0]) rx_b <= rx;
                else rx_a <= rx;
            end
            if (tx_get) tx_rd <= !tx_rd;
            if (rx_pop) rx_rd <= !rx_rd;
            case ({tx_push, tx_get})
                2'b10: tx_count <= tx_count + 2'd1;
                2'b01: tx_count <= tx_count - 2'd1;
                default: ;
            endcase
            case ({rx_put, rx_pop})
                2'b10: rx_count <= rx_count + 2'd1;
                2'b01: rx_count <= rx_count - 2'd1;
                default: ;
            endcase
        end
    end

    task stop_fault;
        begin
            running <= 1'b0;
            done <= 1'b0;
            fault <= 1'b1;
            drive_value <= 4'b0;
            drive_enable <= 4'b0;
        end
    endtask

    always @(posedge clk) begin
        if (!rst_n || clearing) begin
            length <= 0;
            link_valid <= 0;
            return_pc <= 0;
            pc <= 0;
            elapsed <= 0;
            count <= 0;
            rx <= 0;
            tx <= 0;
            open_drain <= 4'hf;
            staged_tx <= 0;
            result <= 0;
            running <= 0;
            done <= 0;
            fault <= 0;
            drive_value <= 0;
            drive_enable <= 0;
        end else if (!fault) begin
            if (host_action) begin
                if (running)
                    stop_fault();
                else begin
                    case (cmd)
                        C_APPEND: if (append_ok) begin
                            length <= length + 1'b1;
                            done <= 1'b0;
                        end else
                            stop_fault();
                        C_CONFIG: open_drain <= arg[3:0];
                        C_DATA: staged_tx <= arg[7:0];
                        C_START: if (length != 0 && arg == {9'd0, length}) begin
                            pc <= 0;
                            link_valid <= 0;
                            elapsed <= 0;
                            count <= 0;
                            rx <= 0;
                            tx <= staged_tx;
                            done <= 0;
                            running <= 1;
                        end else
                            stop_fault();
                        C_ABORT: stop_fault();
                        default: stop_fault();
                    endcase
                end
            end else if (running) begin
                if (pc >= length)
                    stop_fault();
                else begin
                    pc <= next_pc;
                    elapsed <= 0;
                    case (op)
                        I_END: if (imm == 0) begin
                            running <= 0;
                            done <= 1;
                            result <= rx;
                            drive_value <= 0;
                            drive_enable <= 0;
                        end else
                            stop_fault();
                        I_DELAY: if (elapsed != imm) begin
                            elapsed <= elapsed + 1'b1;
                            pc <= pc;
                        end
                        I_DRIVE: begin
                            drive_value <= (drive_value & ~mask) |
                                           (mask & value & ~open_drain[3:0]);
                            drive_enable <= (drive_enable & ~mask) |
                                            (mask & enable & ~(open_drain[3:0] & value));
                        end
                        I_WAIT: if (sampled[wait_lane] != wait_level) begin
                            if (elapsed == {3'b0, wait_limit})
                                stop_fault();
                            else begin
                                elapsed <= elapsed + 1'b1;
                                pc <= pc;
                            end
                        end
                        I_SAMPLE: if (imm[11:3] != 0)
                            stop_fault();
                        else if (direction)
                            rx <= {rx[6:0], sampled[lane]};
                        else
                            rx <= {sampled[lane], rx[7:1]};
                        I_TXBIT: if (imm[11:3] != 0)
                            stop_fault();
                        else begin
                            tx <= direction ? {tx[6:0], 1'b0} : {1'b0, tx[7:1]};
                            drive_value[lane] <= tx_bit && !open_drain[lane];
                            drive_enable[lane] <= !(tx_bit && open_drain[lane]);
                        end
                        I_COUNT: if (imm[11:8] != 0 || count_value == 0)
                            stop_fault();
                        else
                            count <= count_value;
                        I_LOOP: if (imm[11:6] != 0 || {1'b0, target_pc} >= length || count == 0)
                            stop_fault();
                        else begin
                            count <= count - 1'b1;
                            if (count != 1)
                                pc <= {1'b0, target_pc};
                        end
                        I_EXPECT: if (imm[11:3] != 0 || sampled[lane] != direction)
                            stop_fault();
                        I_JUMP: if (imm[11:6] != 0 || {1'b0, target_pc} >= length)
                            stop_fault();
                        else
                            pc <= {1'b0, target_pc};
                        I_CALL: if (imm[11:6] != 0 || {1'b0, target_pc} >= length ||
                                       link_valid || next_pc >= length)
                            stop_fault();
                        else begin
                            return_pc <= next_pc[5:0];
                            link_valid <= 1;
                            pc <= {1'b0, target_pc};
                        end
                        I_RET: if (imm != 0 || !link_valid)
                            stop_fault();
                        else begin
                            pc <= {1'b0, return_pc};
                            link_valid <= 0;
                        end
                        I_BRPIN: if (imm[8:6] != 0 || {1'b0, target_pc} >= length)
                            stop_fault();
                        else if (sampled[wait_lane] == wait_level)
                            pc <= {1'b0, target_pc};
                        // E000 is explicit failure. The E001..EFFF reserved
                        // forms also trap. All release the pins at this edge.
                        I_FAIL: stop_fault();
                        I_QUEUE: if (queue_ready) begin
                            if (!imm[11]) tx <= tx_head;
                        end else if (queue_expired)
                            stop_fault();
                        else begin
                            pc <= pc;
                            if (!queue_forever) elapsed <= elapsed + 1'b1;
                        end
                        I_TXLOAD: if (imm[11:8] == 0)
                            tx <= imm[7:0];
                        else if (imm == 12'h100)
                            tx <= staged_tx;
                        else
                            stop_fault();
                        default: stop_fault();
                    endcase
                end
            end
        end
    end
`ifdef FORMAL
    `include "engine_properties.vh"
`endif
endmodule
`default_nettype wire
