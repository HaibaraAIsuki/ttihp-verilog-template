`include "sram_idle_properties.vh"
`ifndef PPE_LAST_WORD
wire retire_forward = execute && insn==16'ha101;
always @(posedge clk) if(history[0]) begin
    if ($past(retire_forward)) begin
        assert(!fault && running && !done && tx==$past(rx));
        assert(pc==$past(next_pc) && elapsed==0);
        assert($stable({rx,count,result,drive_value,drive_enable,staged_tx,open_drain,filter_enable}));
    end
    cover($past(retire_forward && rx!=tx && rx!=staged_tx) && tx==$past(rx));
    cover($past(retire_forward && tx_push) && tx==$past(rx));
    cover($past(retire_forward && request) && stop_requested);
    cover($past(execute && insn==16'ha102) && fault);
end
`endif
