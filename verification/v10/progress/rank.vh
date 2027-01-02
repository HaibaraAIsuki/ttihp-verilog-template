// SPDX-License-Identifier: Apache-2.0
// A sufficient progress contract using pre-edge, decoded events only.
wire jump_back=f_commit && target_pc<=pc && (
       (op==7 && count>1) || (op==9 && (!insn[8] || equal)) ||
        op==11 || (op==13 && !insn[8] && match_pin));
wire ret_back=f_commit && op==12 && return_pc<=pc;
wire guard_back=f_guard && guard_pc<=pc;
wire forever_block=f_queue && !queue_ready && queue_forever;
wire exception_to_progress=jump_back || ret_back || guard_back || forever_block;
wire [20:0] to_end=21'd256-{12'd0,pc};
wire [20:0] slot_credit=returning ? 21'd4097 : 21'd4096-{9'd0,elapsed};
wire [20:0] rank=running ? (to_end<<12)+to_end+slot_credit : 0;
always @(posedge clk) if(f_seen) begin
    if(running) begin
        assert(pc<=256 && slot_credit>0 && slot_credit<=4097);
        assert(rank>0 && rank<=1052929);
    end
    if($past(f_begin)) assert(rank<=1052928);
    if($past(f_seen && running && !exception_to_progress)) assert(rank<$past(rank));
    cover(running && rank==1052928);
    cover(f_op && op==1 && elapsed!=0 && !exception_to_progress);
    cover(jump_back);
    cover(forever_block);
    cover(f_commit && op==7 && count==1 && !exception_to_progress);
end
