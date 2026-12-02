// The hard macro is replaced with its synchronous read/no-reset contract for
// formal analysis. Cycle traces also exercise the vendor behavioral model.
`ifdef PPE_LAST_WORD
// Explicit long witness for the capacity endpoint; its environment is used
// for this reachability task only, never for the safety proof.
reg [8:0] step = 0;
always @(posedge clk) begin
    if (step < 263) step <= step + 1'b1;
    assume(cmd_valid);
    assume(rst_n == (step != 0));
    if (step > 0 && step <= 256) begin
        assume(cmd == 2);
        assume(arg == (step == 256 ? 16'h0000 : 16'hffff));
    end else if (step == 257) begin
        assume(cmd == 10); assume(arg == 16'hffff);
    end else if (step == 258) begin
        assume(cmd == 5); assume(arg == 256);
    end else assume(cmd == 0);
    cover(step == 260 && done && !fault && length == 256 && base == 255 && last == 255);
end
`else
`include "engine_properties.vh"
reg fetch_known;
reg [7:0] fetch_addr_q;
always @(posedge clk) begin
    if (reset_or_clear || append_ok || bad_seal)
        fetch_known <= 0;
    else if (memory_enable) begin
        fetch_known <= 1;
        fetch_addr_q <= memory_addr;
    end
    if (history[0]) begin
        assert(base <= last);
        if (base != 0) assert({1'b0, base} < length);
        if (running && link_valid)
            assert(return_pc >= base && return_pc <= last);
        if (running && pc < length && inside_window) begin
            assert(fetch_known);
            assert({1'b0, fetch_addr_q} == pc);
        end
        if (fetch_known && written && fetch_addr_q == watched_address)
            assert(insn == watched_data);
        assert(!append_ok || (memory_enable && length < 256 && memory_addr == length[7:0]));
        if ($past(reset_or_clear || bad_seal)) assert(base == 0 && last == 255);
        else if ($past(accepting_window))
            assert({last, base} == $past(arg));
        else assert($stable({last, base}));
        cover($past(accepting_window) && base > 0);
        cover($past(execute && op == I_BRPIN && !bad_instruction && wait_match) &&
              pc == {1'b0, base} && base != 0);
        cover($past(bad_fetch && pc > {1'b0, last}) && fault);
        cover($past(fault && clearing) && !fault && length == 0);
    end
end
`endif
