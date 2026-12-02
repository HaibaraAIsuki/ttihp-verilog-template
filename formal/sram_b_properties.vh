// Reuse the extended-address instruction and queue properties plus the
// independent registered read-address monitor. Add switching invariants here.
`include "sram_properties.vh"
`ifndef PPE_LAST_WORD
reg pending_stop;
always @(posedge clk) begin
    if (context_flush || accepting_start) pending_stop <= 0;
    else if (host_error || bad_fetch || (execute && (bad_instruction || terminal_op)))
        pending_stop <= 0;
    else if (request) pending_stop <= 1;
    if (history[0]) begin
        assert(pending_stop == stop_requested);
        assert(!stop_requested || running);
        assert(parking == (cmd_valid && cmd == C_PARK && arg == 0));
        assert(request == (cmd_valid && cmd == C_REQUEST && arg == 0 && running && !fault));
        assert(!rst_n || selecting == accepting_window);
        if ($past(rst_n && parking)) begin
            assert($stable({length, base, last}));
            assert(!fault && !done && !running && !stop_requested && !tx_count && !rx_count);
        end
        if ($past(accepting_window)) begin
            assert($stable(length) && !stop_requested && !tx_count && !rx_count);
            assert(!running && !done && !fault);
        end
        if ($past(fault && rx_pop && !context_flush)) begin
            assert(fault && rx_count == $past(rx_count) - 1);
            assert($stable(length));
        end
        cover($past(fault && rx_pop && rx_count == 2) && fault && rx_count == 1);
        cover($past(fault && parking && rst_n) && !fault && length != 0);
        cover($past(execute && op == I_FAIL && imm == 1 && request) && done);
        cover($past(execute && op == I_FAIL && imm == 1 && stop_requested && !request) && done);
        cover($past(execute && op == I_QUEUE && !queue_ready && queue_forever && request)
              && running && stop_requested);
    end
end
`endif
