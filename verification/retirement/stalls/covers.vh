// SPDX-License-Identifier: Apache-2.0
// Seven blocked transfers per cover. Counters observe only, never drive
// ready or constrain the formal environment.
reg [2:0] data_stall=0,branch_stall=0,fence_stall=0;
reg after_data=0,at_start=0;
always @(posedge clk) begin
    if(!resetn || !(mem_valid && !mem_instr && !mem_ready)) data_stall<=0;
    else if(data_stall!=7) data_stall<=data_stall+1;
    after_data<=resetn && data_stall==7 && mem_valid && !mem_instr && mem_ready;
    at_start<=resetn && after_data;
    if(!resetn || !(cpu_state==cpu_state_exec && latched_branch && mem_valid && !mem_ready))
        branch_stall<=0;
    else if(branch_stall!=7) branch_stall<=branch_stall+1;
    if(!resetn || !(fence_done && mem_valid && !mem_ready))fence_stall<=0;
    else if(fence_stall!=7)fence_stall<=fence_stall+1;
    if(probe_seen && resetn) begin
        DATA_FENCE: cover(probe_start && at_start && decoder_pseudo_trigger_q && op==32'h0000008f);
        DATA_REJECT: cover(probe_start && at_start && decoder_pseudo_trigger_q && !legal && dst!=0);
        TAKEN_HELD: cover(branch_stall==7 && mem_valid && mem_instr && mem_ready);
        FENCE_HELD: cover(fence_stall==7 && mem_valid && mem_instr && mem_ready);
    end
    RESET_HELD: cover(probe_seen && !resetn && fence_stall==7 && mem_valid && !mem_ready);
end
always @(posedge clk) if(probe_seen && resetn) begin
    MIS_JAL: cover(link_step && !latched_store && branch_destination==32'h1802 && !cpuregs_write);
    MIS_JALR: cover(link_step && latched_stalu && branch_destination==32'h4052 && !cpuregs_write);
    MIS_BRANCH: cover((issue_fetch && latched_branch && latched_store && !latched_stalu && next_pc[1]) && !mem_la_read);
    MIS_DATA: cover(data_bad && mem_do_wdata && !mem_valid);
end
