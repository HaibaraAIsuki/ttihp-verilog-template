/*
 * PPE-1 V9 byte engine and publish/snapshot instructions
 * SPDX-License-Identifier: Apache-2.0
 */
`default_nettype none
// Experimental B601. A verified image may opt in on an enhanced engine.
// The declaration is sticky across PARK and faults until the image is cleared.
module ppe_engine #(parameter ENHANCED=1) (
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
    output wire [7:0] fifo_head,
    input wire group_start,
    input wire [15:0] inbox,
    input wire inbox_valid,
    input wire inbox_fresh,
    output wire [1:0] inbox_sel,
    output wire snapshot,
    output wire publish,
    output wire [15:0] publication
);
    localparam C_NOP = 4'h0, C_CLEAR = 4'h1, C_APPEND = 4'h2,
               C_CONFIG = 4'h3, C_DATA = 4'h4, C_START = 4'h5,
               C_ABORT = 4'h6, C_READ = 4'h7,
               C_TXPUSH = 4'h8, C_RXPOP = 4'h9, C_WINDOW = 4'ha, C_PARK = 4'hb, C_REQUEST = 4'hc, C_SEAL = 4'hd;
    localparam I_END = 4'h0, I_DELAY = 4'h1, I_DRIVE = 4'h2,
               I_WAIT = 4'h3, I_SAMPLE = 4'h4, I_TXBIT = 4'h5,
               I_COUNT = 4'h6, I_LOOP = 4'h7, I_EXPECT = 4'h8,
               I_JUMP = 4'h9, I_TXLOAD = 4'ha, I_CALL = 4'hb, I_RET = 4'hc,
               I_BRPIN = 4'hd, I_FAIL = 4'he, I_QUEUE = 4'hf;

    // length is the validity frontier. Only words previously appended after
    // the latest reset/CLEAR may retire. The RAM needs no reset circuitry.
    reg [8:0] length, pc;
    reg [7:0] base, last;
    reg [7:0] return_pc;
    reg link_valid;
    wire [8:0] next_pc = pc + 1'b1;
    reg [11:0] elapsed;
    reg [3:0] open_drain;
    reg [7:0] staged_tx, tx, rx, count;
    reg [7:0] x, y;
    reg equal;
    assign publication = {x,y};
    reg [3:0] drive_value, drive_enable;
    assign pin_out = {4'b0000, drive_value};
    assign pin_oe = {4'b0000, drive_enable};
    // A released pad must not see its data latch change in the same cycle
    // as output-enable deassertion. Old data on a high-Z lane is observable
    // at the dedicated debug bus but is electrically disconnected.
    wire [3:0] terminal_value = drive_value & drive_enable;

    wire [15:0] insn;
    wire [3:0] op = insn[15:12];
    wire [11:0] imm = insn[11:0];
    wire [3:0] mask = insn[11:8];
    wire [3:0] value = insn[7:4];
    wire [3:0] enable = insn[3:0];
    wire [3:0] next_enable = enable & ~(open_drain & value);
    wire [3:0] data_mask = mask & ~(drive_enable & ~next_enable);
    wire [1:0] lane = insn[1:0];
    wire direction = insn[2];
    wire [7:0] target_pc = insn[7:0];
    wire bad_target = target_pc < base || target_pc > last || {1'b0, target_pc} >= length;
    wire [7:0] count_value = insn[7:0];
    wire [1:0] wait_lane = insn[11:10];
    wire wait_level = insn[9];
    wire [8:0] wait_limit = insn[8:0];
    wire tx_bit = direction ? tx[7] : tx[0];

    (* ASYNC_REG = "TRUE" *) reg [3:0] first, synchronized;
    always @(posedge clk) begin
        first <= pin_in[3:0];
        synchronized <= first;
    end
    wire [3:0] sampled;
    reg [3:0] filter_enable;
    wire _unused = &{1'b0, pin_in[7:4]};

    // READ and NOP can coincide with any instruction without stalling pins.
    // Qualified stream commands do not stall the executor. The host and
    // engine each see the FIFO state from before the active edge.
    reg [1:0] tx_count, rx_count;
    reg tx_rd, rx_rd;
    reg [7:0] tx_a, tx_b, rx_a, rx_b;
    reg stop_requested, sealed;
    reg [15:0] upload_crc;
    // CRC-16/CCITT-FALSE over uploaded words, high byte first. The unrolled
    // recurrence is off the pin-timing path. The host can detect a corrupt
    // assembled image before executing it. This is an error check only.
    function [15:0] update_crc;
        input [15:0] state, payload;
        reg [15:0] crc_work;
        integer k;
        begin
            crc_work = state;
            for (k=15; k>=0; k=k-1)
                crc_work = {crc_work[14:0],1'b0} ^ ((crc_work[15] ^ payload[k]) ? 16'h1021 : 16'h0000);
            update_crc = crc_work;
        end
    endfunction
    wire [15:0] next_crc = update_crc(upload_crc,arg);
    wire tx_ready = tx_count != 2;
    wire rx_valid = rx_count != 0;
    wire [7:0] tx_head = tx_rd ? tx_b : tx_a;
    assign fifo_head = !rx_valid ? 8'h00 : (rx_rd ? rx_b : rx_a);
    assign fifo_status = {sealed, stop_requested, tx_count, rx_count, (tx_ready && !fault), rx_valid};
    wire tx_push = rst_n && !fault && cmd_valid && cmd == C_TXPUSH &&
                   arg[15:8] == 0 && tx_ready;
    wire rx_pop = rst_n && cmd_valid && cmd == C_RXPOP &&
                  arg == 0 && rx_valid;
    wire parking = cmd_valid && cmd == C_PARK && arg == 0;
    // An idle/DONE request can arrive just after natural completion.
    wire request_cmd = cmd_valid && cmd == C_REQUEST && arg == 0;
    wire request = request_cmd && running && !fault;
    reg profile;
    wire isolated = (ENHANCED != 0) && profile;
    wire selecting = (!isolated || !arg[15]) && cmd_valid && cmd == C_WINDOW && !running && !fault &&
                     arg[7:0] <= arg[15:8] && {1'b0,arg[15:8]} < length;
    wire host_action = cmd_valid && cmd != C_NOP && cmd != C_READ && !tx_push && !rx_pop && !request_cmd;
    wire clearing = cmd_valid && cmd == C_CLEAR;
    wire append_ok = rst_n && !fault && !running && cmd_valid &&
                     cmd == C_APPEND && !sealed && length < 9'd256;
    ppe_sample_filter sample_filter (
        .clk(clk), .rst_n(rst_n && !clearing && !parking && !selecting), .sampled(synchronized),
        .enable(filter_enable), .observed(sampled)
    );


    reg guard_en, guard_level;
    reg [1:0] guard_lane;
    reg [7:0] guard_pc;
    wire guard_hit = isolated && guard_en && sampled[guard_lane] == guard_level;

    reg tbl_op;
    wire returning = isolated && tbl_op;
    wire tbl_req = isolated && insn[15:8] == 8'ha5 && insn[5:0] == 0;
    wire [7:0] tbl_addr = {insn[7:6],rx[5:0]};
    wire tbl_bad = !tbl_addr[7]; // B601 always has exactly 256 uploaded words
    wire in_exec = pc < length && pc >= {1'b0, base} && pc <= {1'b0,last};
    // Publishing is a retirement effect. The receiver sees the previous
    // committed pair on a simultaneous snapshot.
    wire mail_retire = rst_n && !guard_hit && !returning && running && !fault && !host_action &&
        pc < length && pc >= {1'b0,base} && pc <= {1'b0,last};
    assign publish = mail_retire && insn == 16'ha108;
    // A107 is the original V9 SNAP. A110..A117 carry the source in bits 1:0.
    assign inbox_sel = insn[4] ? insn[1:0] : 2'd1;
    assign snapshot = mail_retire && (insn == 16'ha107 || insn[15:2] == 14'h2844);

    wire execute_queue = rst_n && !guard_hit && !returning && !fault && !host_action && running &&
                         pc < length && pc >= {1'b0, base} && pc <= {1'b0, last} && op == I_QUEUE;
    wire queue_ready = imm[11] ? (rx_count != 2) : (tx_count != 0);
    wire queue_forever = imm[10:0] == 11'h7ff;
    wire queue_expired = !queue_forever && elapsed == {1'b0, imm[10:0]};
    wire tx_get = execute_queue && !imm[11] && queue_ready;
    wire rx_put = execute_queue && imm[11] && queue_ready;

    // On a read edge the single-port SRAM registers its data. Present the
    // address for the next retire slot. The macro holds its registered
    // output while disabled. No read is necessary for a held instruction
    // or a taken branch to its own address. A START always primes the port,
    // including a restart at the same address after writes or a prior fault.
    // Select the enable alongside the address. Sequential advance always
    // changes the low byte, even at 0xff. Only taken branches and RET
    // need comparisons, which can run before the address mux.
    wire target_changed = target_pc != pc[7:0];
    wire return_changed = return_pc != pc[7:0];
    reg fetch_changed;
    reg [7:0] next_fetch;
    always @* begin
        if (!running) begin
            next_fetch = base;
            fetch_changed = 1'b0;
        end else if (guard_hit) begin
            next_fetch = guard_pc;
            fetch_changed = 1'b1; // also refetch if returning a table word

        end else if (returning) begin
            next_fetch = pc[7:0];
            fetch_changed = in_exec;
        end else if (tbl_req) begin
            next_fetch = tbl_addr;
            fetch_changed = !tbl_bad;
        end else begin
            next_fetch = next_pc[7:0];
            fetch_changed = 1'b1;
            case (op)
                I_DELAY: if (elapsed != imm)
                    {fetch_changed, next_fetch} = {1'b0, pc[7:0]};
                I_WAIT: if (sampled[wait_lane] != wait_level)
                    {fetch_changed, next_fetch} = {1'b0, pc[7:0]};
                I_QUEUE: if (!queue_ready)
                    {fetch_changed, next_fetch} = {1'b0, pc[7:0]};
                I_LOOP: if (count != 1)
                    {fetch_changed, next_fetch} = {target_changed, target_pc};
                I_JUMP: if (!imm[8] || equal)
                    {fetch_changed, next_fetch} = {target_changed, target_pc};
                I_CALL: {fetch_changed, next_fetch} = {target_changed, target_pc};
                I_RET: {fetch_changed, next_fetch} = {return_changed, return_pc};
                I_BRPIN: if ((!isolated || !imm[8]) && sampled[wait_lane] == wait_level)
                    {fetch_changed, next_fetch} = {target_changed, target_pc};
                default: ;
            endcase
        end
    end
    wire launch = (group_start || (cmd_valid && cmd == C_START)) && !running && !fault;
    // No upper-half read by speculative fetches, an invalid PC, or a return word.
    wire data_read = tbl_req && in_exec && !guard_hit && !returning && !host_action;
    wire read_allowed = !isolated || !next_fetch[7] || data_read;
    wire memory_enable = rst_n && (append_ok || launch || (running && fetch_changed && read_allowed));
    wire [7:0] memory_addr = append_ok ? length[7:0] : next_fetch;
`ifdef PPE_PORTABLE_RAM
    // FPGA/formal substitute implements the vendor model's one-edge read.
    reg [15:0] memory [0:255];
    reg [15:0] word_q;
    always @(posedge clk) if (memory_enable) begin
        if (append_ok) memory[memory_addr] <= arg;
        else word_q <= memory[memory_addr];
    end
    assign insn = word_q;
`else
    RM_IHPSG13_1P_256x16_c2_bm_bist sram (
        .A_CLK(clk), .A_MEN(memory_enable), .A_WEN(append_ok), .A_REN(!append_ok),
        .A_ADDR(memory_addr), .A_DIN(arg), .A_DOUT(insn), .A_BM(16'hffff),
        .A_DLY(1'b1), .A_BIST_EN(1'b0), .A_BIST_CLK(1'b0), .A_BIST_MEN(1'b0),
        .A_BIST_WEN(1'b0), .A_BIST_REN(1'b0), .A_BIST_ADDR(8'b0),
        .A_BIST_DIN(16'b0), .A_BIST_BM(16'b0)
    );
`endif

    // With two entries, the next write address is read address + occupancy
    // modulo two. Invalid storage contents are never reported as queued data.
    always @(posedge clk) begin
        if (!rst_n || clearing || parking || selecting) begin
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
            guard_en <= 0; tbl_op <= 0;
            running <= 1'b0;
            done <= 1'b0;
            fault <= 1'b1;
            stop_requested <= 0;
            drive_value <= terminal_value;
            drive_enable <= 4'b0;
        end
    endtask

    always @(posedge clk) begin
        // Housekeeping is one full clock after release; no host/ISA latency.
        if (!running) drive_value <= 0;
        if (!rst_n || clearing || parking || selecting) begin
            guard_en <= 0; guard_level <= 0; guard_lane <= 0; guard_pc <= 0; tbl_op <= 0;
            if (!rst_n || clearing) profile <= 0;
            // Reset/CLEAR invalidate storage. PARK and valid WINDOW retain it.
            if (!rst_n || clearing) begin
                length <= 0;
                upload_crc <= 16'hffff;
                sealed <= 0;
                base <= 0;
                last <= 8'hff;
            end else if (selecting) begin
                base <= arg[7:0];
                last <= arg[15:8];
            end
            stop_requested <= 0;
            link_valid <= 0;
            return_pc <= 0;
            pc <= 0;
            elapsed <= 0;
            count <= 0;
            rx <= 0;
            tx <= 0;
            open_drain <= 4'hf;
            filter_enable <= 0;
            staged_tx <= 0;
            x <= 0;
            y <= 0;
            equal <= 0;
            result <= 0;
            running <= 0;
            done <= 0;
            fault <= 0;
            // TT masks OE combinationally while rst_n/ena are low. Normal
            // host operations instead preserve data during a release edge.
            drive_value <= !rst_n ? 4'b0 : terminal_value;
            drive_enable <= 0;
        end else if (!fault) begin
            if (request) stop_requested <= 1;
            if (group_start) begin
                guard_en <= 0; guard_level <= 0; guard_lane <= 0; guard_pc <= 0; tbl_op <= 0;
                // The group controller has checked every member at once.
                pc <= {1'b0,base};
                link_valid <= 0;
                elapsed <= 0;
                count <= 0;
                rx <= 0;
                tx <= staged_tx;
                done <= 0;
                stop_requested <= 0;
                running <= 1;
                x <= 0;
                y <= 0;
                equal <= 0;
            end else if (host_action) begin
                if (running)
                    stop_fault();
                else begin
                    case (cmd)
                        C_APPEND: if (append_ok) begin
                            length <= length + 1'b1;
                            upload_crc <= next_crc;
                            done <= 1'b0;
                        end else
                            stop_fault();
                        C_SEAL: if (length != 0 && arg == upload_crc) begin
                            sealed <= 1;
                        end else begin
                            profile <= 0;
                            // Invalidate on mismatched checksum. A later PARK
                            // may clear the fault but cannot start this image.
                            length <= 0;
                            link_valid <= 0;
                            base <= 0;
                            last <= 8'hff;
                            sealed <= 0;
                            upload_crc <= 16'hffff;
                            stop_fault();
                        end
                        4'he: if (ENHANCED != 0 && arg == 16'hb601 && sealed &&
                                   length == 9'd256 && !last[7] && !base[7])
                            profile <= 1;
                        else stop_fault();
                        C_CONFIG: begin
                            open_drain <= arg[3:0];
                            filter_enable <= arg[7:4];
                        end
                        C_DATA: staged_tx <= arg[7:0];
                        C_START: if (length != 0 && arg == {7'd0, length}) begin
                            guard_en <= 0; guard_level <= 0; guard_lane <= 0; guard_pc <= 0; tbl_op <= 0;
                            pc <= {1'b0, base};
                            link_valid <= 0;
                            elapsed <= 0;
                            count <= 0;
                            rx <= 0;
                            tx <= staged_tx;
                            x <= 0;
                            y <= 0;
                            equal <= 0;
                            done <= 0;
                            stop_requested <= 0;
                            running <= 1;
                        end else
                            stop_fault();
                        C_ABORT: stop_fault();
                        default: stop_fault();
                    endcase
                end
            end else if (running) begin
                if (!returning && !in_exec)
                    stop_fault();
                else if (guard_hit) begin
                    pc <= {1'b0,guard_pc};
                    elapsed <= 0;
                    guard_en <= 0;
                    tbl_op <= 0;
                end

                else if (returning) begin
                    tbl_op <= 0;
                    if (!in_exec) stop_fault();
                    else begin
                        tx <= insn[7:0];
                        equal <= insn[8];
                    end
                end
                else if (tbl_req) begin
                    if (tbl_bad) stop_fault();
                    else begin
                        pc <= next_pc;
                        elapsed <= 0;
                        tbl_op <= 1;
                    end
                end
                else begin
                    pc <= next_pc;
                    elapsed <= 0;
                    case (op)
                        I_END: if (imm == 0) begin
                            guard_en <= 0; tbl_op <= 0;
                            running <= 0;
                            stop_requested <= 0;
                            done <= 1;
                            result <= rx;
                            drive_value <= terminal_value;
                            drive_enable <= 0;
                        end else
                            stop_fault();
                        I_DELAY: if (elapsed != imm) begin
                            elapsed <= elapsed + 1'b1;
                            pc <= pc;
                        end
                        I_DRIVE: begin
                            drive_value <= (drive_value & ~data_mask) |
                                           (data_mask & value & ~open_drain);
                            drive_enable <= (drive_enable & ~mask) | (mask & next_enable);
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
                        I_TXBIT: if (imm[11:5] != 0 || (imm[4] && !imm[3]) ||
                                     (imm[3] && lane == 3))
                            stop_fault();
                        else begin
                            if (imm[3]) begin
                                drive_value[3] <= imm[4] && !open_drain[3];
                                drive_enable[3] <= !(imm[4] && open_drain[3]);
                            end
                            tx <= direction ? {tx[6:0], 1'b0} : {1'b0, tx[7:1]};
                            drive_value[lane] <= tx_bit && !open_drain[lane];
                            drive_enable[lane] <= !(tx_bit && open_drain[lane]);
                        end
                        I_COUNT: if (imm[11:8] != 0 || count_value == 0)
                            stop_fault();
                        else
                            count <= count_value;
                        I_LOOP: if (imm[11:8] != 0 || bad_target || count == 0)
                            stop_fault();
                        else begin
                            count <= count - 1'b1;
                            if (count != 1)
                                pc <= {1'b0, target_pc};
                        end
                        I_EXPECT: if (imm[11:3] != 0 || sampled[lane] != direction)
                            stop_fault();
                        I_JUMP: if (imm[11:9] != 0 || bad_target)
                            stop_fault();
                        else if (!imm[8] || equal)
                            pc <= {1'b0, target_pc};
                        I_CALL: if (imm[11:8] != 0 || bad_target ||
                                       link_valid || next_pc >= length || next_pc > {1'b0,last})
                            stop_fault();
                        else begin
                            return_pc <= next_pc[7:0];
                            link_valid <= 1;
                            pc <= {1'b0, target_pc};
                        end
                        I_RET: if (imm != 0 || !link_valid)
                            stop_fault();
                        else begin
                            pc <= {1'b0, return_pc};
                            link_valid <= 0;
                        end
                        I_BRPIN: if (bad_target || (imm[8] && !isolated))
                            stop_fault();
                        else if (imm[8]) begin
                            guard_en <= 1;
                            guard_lane <= wait_lane;
                            guard_level <= wait_level;
                            guard_pc <= target_pc;
                        end
                        else if (sampled[wait_lane] == wait_level)
                            pc <= {1'b0, target_pc};
                        // E000 is explicit failure. E001 is a cooperative stop point.
                        I_FAIL: if (imm == 1) begin
                            // A program places CHECKPOINT after it has finished
                            // STOP, idle symbols or another protocol boundary.
                            if (stop_requested || request) begin
                                guard_en <= 0; tbl_op <= 0;
                                running <= 0;
                                done <= 1;
                                stop_requested <= 0;
                                result <= rx;
                                drive_value <= terminal_value;
                                drive_enable <= 0;
                            end
                        end else stop_fault();
                        I_QUEUE: if (queue_ready) begin
                            if (!imm[11]) tx <= tx_head;
                        end else if (queue_expired)
                            stop_fault();
                        else begin
                            pc <= pc;
                            if (!queue_forever) elapsed <= elapsed + 1'b1;
                        end
                        I_TXLOAD: case (imm[11:8])
                            0: tx <= imm[7:0];
                            1: case (imm[7:0])
                                0: tx <= staged_tx;
                                1: tx <= rx;
                                2: x <= rx;
                                3: y <= rx;
                                4: tx <= x;
                                5: tx <= y;
                                6: equal <= (rx & x) == (y & x);
                                7, 16, 17, 18, 19: begin
                                    equal <= inbox_valid;
                                    {x,y} <= inbox_valid ? inbox : 16'b0;
                                end
                                8: ; // PUBLISH
                                10: if (isolated) guard_en <= 0; else stop_fault();
                                20, 21, 22, 23: equal <= inbox_fresh;
                                9: equal <= rx == x;
                                default: stop_fault();
                            endcase
                            2: equal <= rx == imm[7:0];
                            3: x <= imm[7:0];
                            4: y <= imm[7:0];
                            default: stop_fault();
                        endcase
                        default: stop_fault();
                    endcase
                end
            end
        end
    end
`ifdef FORMAL
    `include "forward_properties.vh"
`endif
endmodule
`default_nettype wire
