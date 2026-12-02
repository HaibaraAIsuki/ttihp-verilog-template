// Included inside ppe_engine only for formal analysis. Check transitions at
// clock edges for all command and pin inputs after at least one reset edge.
reg [1:0] history = 0;
wire reset_or_clear = !rst_n || clearing;
`ifdef PPE_V4C
wire seal_attempt = rst_n && !fault && !running && cmd_valid && cmd == C_SEAL;
wire good_seal = seal_attempt && length != 0 && arg == upload_crc;
wire bad_seal = seal_attempt && !good_seal;
`else
wire good_seal = 1'b0, bad_seal = 1'b0;
`endif
`ifdef PPE_V4B
wire context_flush = reset_or_clear || parking || selecting;
wire terminal_op = op == I_END || (op == I_FAIL && imm == 1 && (stop_requested || request));
wire fail_op = op == I_FAIL && imm != 1;
`else
wire context_flush = reset_or_clear;
wire terminal_op = op == I_END;
wire fail_op = op == 4'he;
`endif
`ifdef PPE_V4
localparam F_ABITS = 8;
wire [8:0] entry_address = {1'b0, base};
wire inside_window = pc >= {1'b0, base} && pc <= {1'b0, last};
wire address_legal = target_pc >= base && target_pc <= last && {1'b0,target_pc} < length;
wire return_ok = next_pc < length && next_pc <= {1'b0, last};
wire accepting_window = !reset_or_clear && !fault && !running && cmd_valid && cmd == C_WINDOW &&
                        arg[7:0] <= arg[15:8] && {1'b0, arg[15:8]} < length;
`else
localparam F_ABITS = 6;
wire [6:0] entry_address = 7'd0;
wire inside_window = 1'b1;
wire address_legal = {1'b0,target_pc} < length;
wire return_ok = next_pc < length;
wire accepting_window = 1'b0;
`endif
wire execute = !context_flush && !fault && !host_action && running && pc < length && inside_window;
wire accepting_start = rst_n && !fault && !running && cmd_valid &&
                       cmd == C_START && length != 0 && arg == {9'd0, length};
wire narrow_reserved = |imm[11:3];
wire target_valid = imm[11:F_ABITS] == 0 && address_legal;

// Track an arbitrary image word with no initialization assumption about RAM.
// The frontier must protect a loader-validated word before it is executed.
(* anyconst *) reg [F_ABITS-1:0] watched_address;
reg written;
reg [15:0] watched_data;
always @(posedge clk) begin
    if (reset_or_clear || bad_seal)
        written <= 0;
    else if (append_ok && length[F_ABITS-1:0] == watched_address) begin
        written <= 1;
        watched_data <= arg;
    end
end

wire wait_match = sampled[wait_lane] == wait_level;
`ifdef PPE_TXFROMRX
wire forward_word = imm == 12'h101;
`else
wire forward_word = 1'b0;
`endif
wire bad_instruction =
    (op == I_END && imm != 0) ||
    (op == I_WAIT && !wait_match && elapsed == {3'b0, wait_limit}) ||
    ((op == I_SAMPLE || op == I_TXBIT || op == I_EXPECT) && narrow_reserved) ||
    (op == I_EXPECT && sampled[lane] != direction) ||
    (op == I_COUNT && (imm[11:8] != 0 || count_value == 0)) ||
    (op == I_LOOP && (count == 0 || !target_valid)) ||
    (op == I_JUMP && !target_valid) ||
    (op == I_TXLOAD && imm[11:8] != 0 && imm != 12'h100 && !forward_word) ||
    (op == I_CALL && (!target_valid || link_valid || !return_ok)) ||
    (op == I_RET && (imm != 0 || !link_valid)) ||
`ifdef PPE_V2
    (op == I_BRPIN && (imm[8:F_ABITS] != 0 || !address_legal)) ||
`ifdef PPE_V3
    fail_op || (op == I_QUEUE && !queue_ready && queue_expired);
`else
    op >= I_FAIL;
`endif
`else
    op > I_RET;
`endif
wire branch_taken =
`ifdef PPE_V2
    op == I_BRPIN && wait_match;
`else
    1'b0;
`endif
wire forever_hold =
`ifdef PPE_V3
    op == I_QUEUE && !queue_ready && queue_forever;
`else
    1'b0;
`endif
wire replace_tx =
`ifdef PPE_V3
    tx_get;
`else
    1'b0;
`endif
wire holding =
`ifdef PPE_V3
    (op == I_QUEUE && !queue_ready) ||
`endif
    (op == I_DELAY && elapsed != imm) || (op == I_WAIT && !wait_match);
wire legal_host_write =
    (cmd == C_CONFIG || cmd == C_DATA || append_ok || accepting_start || accepting_window || good_seal);
wire host_error = !context_flush && !fault && host_action &&
                  (running || !legal_host_write);
wire bad_fetch = !context_flush && !fault && !host_action && running && (pc >= length || !inside_window);

integer i;
always @(posedge clk) begin
    history <= {history[0], 1'b1};
    if (!history[0]) assume(!rst_n);
    if (history[0]) begin
        assert(length <= (1 << F_ABITS));
        if (link_valid) assert({1'b0, return_pc} < length);
        assert(!running || (!done && !fault && length != 0 && pc <= length));
        assert(!done || (!fault && !running));
`ifdef PPE_PAD_HOLD
        assert((drive_value & open_drain & drive_enable) == 0);
        assert(running || drive_enable == 0);
`else
        assert((drive_value & open_drain) == 0);
        assert(running || (drive_enable == 0 && drive_value == 0));
`endif
        assert(pin_out[7:4] == 0 && pin_oe[7:4] == 0);
        assert(written == ({1'b0, watched_address} < length));
        if (written) assert(memory[watched_address] == watched_data);
        if (execute && pc[F_ABITS-1:0] == watched_address)
            assert(written && insn == watched_data);

        if ($past(reset_or_clear)) begin
            assert(length == 0 && pc == 0 && !running && !fault && !done);
            assert(result == 0 && staged_tx == 0 && open_drain == 4'hf);
        end else begin
            if ($past(bad_seal)) assert(length == 0);
            else if ($past(append_ok)) assert(length == $past(length) + 7'd1);
            else assert(length == $past(length));
            if ($past(!context_flush && (fault || host_error || bad_fetch || (execute && bad_instruction))))
                assert(fault);
            if ($past(fault && !context_flush)) begin
                assert($stable({length, result, running, done, drive_enable}));
`ifdef PPE_PAD_HOLD
                assert(drive_value == 0);
`else
                assert($stable(drive_value));
`endif
            end
        end

        if ($past(context_flush)) begin
            assert(!running && !done && !fault && pc == 0 && elapsed == 0);
            assert(tx == 0 && rx == 0 && count == 0 && !link_valid && result == 0);
            assert(staged_tx == 0 && open_drain == 4'hf && drive_enable == 0);
        end
        if ($past(accepting_start))
            assert(running && !done && !fault && pc == $past(entry_address) && elapsed == 0 &&
                   !link_valid && count == 0 && tx == $past(staged_tx) && rx == 0);
        if ($past(!context_flush)) begin
            if ($past(!fault && !running && cmd_valid && cmd == C_DATA))
                assert(staged_tx == $past(arg[7:0]));
            else assert($stable(staged_tx));
            if ($past(!fault && !running && cmd_valid && cmd == C_CONFIG))
                assert(open_drain == $past(arg[3:0]));
            else assert($stable(open_drain));
            if (!$past(execute && !bad_instruction && terminal_op))
                assert($stable(result));
        end
        if ($past(execute && !bad_instruction)) begin
            if (!$past(holding)) assert(elapsed == 0);
            if (!$past(terminal_op || op == I_DRIVE || op == I_TXBIT))
                assert($stable({drive_value, drive_enable}));
            if (!$past(op == I_SAMPLE)) assert($stable(rx));
            if (!$past(op == I_TXBIT || op == I_TXLOAD || replace_tx)) assert($stable(tx));
            if (!$past(op == I_COUNT || op == I_LOOP)) assert($stable(count));
            if (!$past(op == I_CALL || op == I_RET)) assert($stable(link_valid));
            if (!$past(op == I_CALL)) assert($stable(return_pc));
            assert(!fault);
            if ($past(terminal_op)) begin
                assert(done && !running && result == $past(rx));
            end else begin
                assert(running);
                if ($past(op == I_RET))
                    assert(!link_valid && pc == {1'b0, $past(return_pc)});
                else if ($past(op == I_JUMP || op == I_CALL || branch_taken ||
                               (op == I_LOOP && count > 1)))
                    assert(pc == {1'b0, $past(target_pc)});
                else if ($past(holding)) begin
                    assert(pc == $past(pc));
                    if ($past(forever_hold)) assert(elapsed == 0);
                    else assert(elapsed == $past(elapsed) + 12'd1);
                end
                else
                    assert(pc == $past(pc) + 7'd1);
                if ($past(op == I_DRIVE)) begin
                    for (i = 0; i < 4; i = i + 1) begin
                        if (!$past(mask[i]))
                            assert($stable({drive_value[i], drive_enable[i]}));
`ifdef PPE_PAD_HOLD
                        else if ($past(drive_enable[i] && !(enable[i] && !(open_drain[i] && value[i])))) begin
                            assert(!drive_enable[i]);
                            assert($stable(drive_value[i]));
                        end
`endif
                        else if (open_drain[i])
                            assert(drive_enable[i] == $past(enable[i] && !value[i]));
                        else
                            assert({drive_enable[i],drive_value[i]} == $past({enable[i],value[i]}));
                    end
                end
                if ($past(op == I_TXBIT)) begin
                    for (i = 0; i < 4; i = i + 1) begin
                        if ($past(lane) != i)
                            assert($stable({drive_value[i], drive_enable[i]}));
                        else begin
                            assert(drive_enable[i] == !(open_drain[i] && $past(tx_bit)));
                            assert(drive_value[i] == (!open_drain[i] && $past(tx_bit)));
                        end
                    end
                    if ($past(direction)) assert(tx == {$past(tx[6:0]), 1'b0});
                    else assert(tx == {1'b0, $past(tx[7:1])});
                end
                if ($past(op == I_SAMPLE)) begin
                    if ($past(direction)) assert(rx == {$past(rx[6:0]), $past(sampled[lane])});
                    else assert(rx == {$past(sampled[lane]), $past(rx[7:1])});
                end
                if ($past(op == I_CALL)) assert(link_valid && return_pc == $past(next_pc[F_ABITS-1:0]));
                if ($past(op == I_LOOP)) assert(count == $past(count) - 8'd1);
                if ($past(op == I_COUNT)) assert(count == $past(count_value));
                if ($past(op == I_TXLOAD))
                    assert(tx == ($past(forward_word) ? $past(rx) :
                                  $past(imm[8]) ? $past(staged_tx) : $past(imm[7:0])));
            end
        end
`ifdef PPE_V2
        cover($past(execute && !bad_instruction && op == I_BRPIN && wait_match));
        cover($past(execute && !bad_instruction && op == I_BRPIN && !wait_match));
        cover($past(execute && op == I_FAIL && imm == 0 && drive_enable != 0) && fault);
`endif
        cover(done && result != 0);
        cover($past(execute && op == I_RET && !bad_instruction));
        cover(drive_enable != 0 && (open_drain & drive_enable) != 0);
        cover(fault && $past(running && drive_enable != 0 && cmd_valid && cmd == C_ABORT));
        cover($past(done && accepting_start) && running);
    end
    if (history[1])
`ifdef PPE_V4C
        assert(synchronized == $past(pin_in[3:0], 2));
`else
        assert(sampled == $past(pin_in[3:0], 2));
`endif
end
`ifdef PPE_V3
`include "stream_properties.vh"
`endif
