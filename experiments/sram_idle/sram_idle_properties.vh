// Keep all v4d constraints/properties. One shared arbitrary SRAM image feeds
// two independently registered read outputs. The shadow issues every read
// issued by v4d. It deliberately does not use the candidate's A_MEN.
`include "pad_release_properties.vh"
`ifndef PPE_LAST_WORD
wire baseline_men = rst_n && (append_ok || launch || running);
wire baseline_read = baseline_men && !append_ok;
wire optimized_read = memory_enable && !append_ok;
reg [15:0] baseline_q;
reg baseline_known;
always @(posedge clk) begin
    if (baseline_read) baseline_q <= memory[memory_addr];
    if (!rst_n) baseline_known <= 0;
    else if (baseline_read) baseline_known <= 1;
    if (history[0]) begin
        // Applies even to an already running, out-of-window/overflow PC
        // whose next retirement faults. Only the eight address bits matter.
        if (running) begin
            assert(fetch_known && baseline_known);
            assert(fetch_addr_q == pc[7:0]);
        end
        if (fetch_known) assert(insn==memory[fetch_addr_q]);
        if (baseline_known) assert(insn==baseline_q);
        assert(!memory_enable || baseline_men);
        if (rst_n && running && memory_addr==pc[7:0]) assert(!optimized_read);
        if (baseline_read && !optimized_read) begin
            assert(running && !launch && !append_ok);
            assert(memory_addr==pc[7:0] && insn==memory[memory_addr]);
        end
        if ($past(baseline_read && !optimized_read)) assert($stable(insn));
        if (rst_n && launch) assert(optimized_read && memory_addr==base);
        if (append_ok) assert(memory_enable);
        cover(baseline_read && !optimized_read && op==I_DELAY);
        cover(baseline_read && !optimized_read && op==I_WAIT);
        cover(baseline_read && !optimized_read && op==I_QUEUE);
        cover(baseline_read && !optimized_read && op==I_JUMP);
        cover(running && op==I_JUMP && optimized_read && memory_addr!=pc[7:0]);
        cover($past(baseline_read && !optimized_read) && optimized_read);
    end
end
`endif
