// SPDX-License-Identifier: Apache-2.0
// A load or store may stall after the next instruction has been prefetched.
// Keep a second reference decode for that future word. The normal dispatch
// observer continues to use only probe_instruction for the current word.
wire saved=(mem_do_rdata || mem_do_wdata) && !decoder_trigger && cpu_state!=cpu_state_trap;
generate if (1) begin : pending
    wire [31:0] op=probe_code;
    wire [2:0] f=op[14:12];
    wire [6:0] hi=op[31:25];
`include "model.vh"
    always @(posedge clk) if(probe_seen && saved) begin
        assert(!probe_start && !fence_exec && !fence_done && !rejected_first && !rejected_stop);
        assert(probe_have && probe_addr==reg_next_pc);
        assert(mem_valid && !mem_instr);
        assert(!latched_branch && !compressed_instr);
        assert(decoded_rs1==s1 && decoded_rs2==s2 && decoded_rd==dst);
        assert(instr_trap==(!legal || is_sys));
        assert(instr_fence==is_fence);
        assert(instr_jal==is_j && instr_jalr==(opc==7'h67 && !f));
        if(decoder_trigger_q) begin
            assert(next_insn_opcode==op);
        end else begin
            assert(cached_insn_opcode==(&op[1:0] ? op : {16'b0,op[15:0]}));
            assert(cached_insn_rs1==s1 && cached_insn_rs2==s2);
        end
        if(legal) begin
`define BOUND(x) assert(x)
`include "saved.vh"
`undef BOUND
        end
    end
    // The decoder uses parallel cases. Check that the trap path cannot
    // overlap a stale shift, upper-immediate or arithmetic-immediate path.
    always @(posedge clk) if(probe_seen && saved && !legal) begin
        assert(!instr_retirq && !instr_lui && !instr_auipc);
        assert(!is_lui_auipc_jal && !is_slli_srli_srai && !is_jalr_addi_slti_sltiu_xori_ori_andi);
    end
end endgenerate

// While the read for the fall-through address stalls, the branch decision
// must stay taken. The ALU flags are live, and latched_stalu selects which
// of the two target paths will be used when the stall ends.
always @(posedge clk) if(probe_seen && cpu_state==cpu_state_exec && latched_branch) begin
    assert(alu_out_0 && latched_store);
    assert(mem_valid && mem_instr);
end
always @(posedge clk) if(probe_seen && cpu_state==cpu_state_exec && is_beq_bne_blt_bge_bltu_bgeu) begin
    assert($onehot({instr_beq,instr_bne,instr_bge,instr_bgeu,instr_blt,instr_bltu}));
    assert(is_slti_blt_slt==instr_blt && is_sltiu_bltu_sltu==instr_bltu);
    assert(!instr_slti && !instr_slt && !instr_sltiu && !instr_sltu);
    assert(mem_valid && mem_instr);
end
always @(posedge clk) if(probe_seen && cpu_state!=cpu_state_trap) begin
    if(cpu_state!=cpu_state_fetch) assert(!latched_stalu);
    if(cpu_state==cpu_state_fetch && latched_branch && latched_stalu) begin
        assert(!mem_do_rinst && !mem_do_prefetch && !mem_valid && latched_store);
    end
    if(mem_valid && mem_instr && !(cpu_state==cpu_state_exec && latched_branch)) assert(mem_addr==reg_next_pc);
end

// Compare the look-ahead address and the request actually registered on
// the next edge. A misaligned control target must never be rounded down
// and read. A valid previously issued fall-through fetch may complete.
wire issue_fetch= !mem_state && (mem_do_prefetch || mem_do_rinst) && cpu_state!=cpu_state_trap;
wire link_step=cpu_state==cpu_state_fetch && latched_branch && |latched_rd;
wire [31:0] branch_destination=!latched_store ? reg_next_pc : latched_stalu ? alu_out_q : reg_out;
always @(posedge clk) if(probe_seen) begin
    if(issue_fetch) begin
        assert(!mem_la_write && mem_la_read==(resetn && !next_pc[1]));
        if(mem_la_read) assert(mem_la_addr==next_pc);
    end
    if($past(resetn && issue_fetch)) begin
        assert(mem_valid==!$past(next_pc[1]));
        if(mem_valid) assert(mem_addr==$past(next_pc) && mem_instr);
    end
    if(link_step) begin
        assert(cpuregs_write==!branch_destination[1]);
        if(cpuregs_write) assert(cpuregs_wrdata==reg_pc+4);
    end
    if(cpu_state==cpu_state_fetch && reg_pc[1]) begin
        assert(!cpuregs_write && !mem_valid && !mem_la_read && !mem_la_write);
    end
    if($past(resetn && cpu_state==cpu_state_fetch && reg_pc[1])) assert(cpu_state==cpu_state_trap && !mem_valid);
end
always @(posedge clk) if(probe_seen && cpu_state!=cpu_state_trap) begin
    if(cpu_state==cpu_state_shift || cpu_state==cpu_state_ld_rs1) assert(mem_do_prefetch || instr_jalr);
    if(mem_state==3 && !latched_branch) assert(probe_addr==reg_next_pc);
    if(probe_have && mem_state==0 && decoder_pseudo_trigger) assert(probe_addr==reg_next_pc);
end

// Preserve the unrounded data address until the alignment decision.
wire data_bad=(mem_do_rdata || mem_do_wdata) && ((reg_op1[0] && mem_wordsize<2) || (reg_op1[1] && !mem_wordsize));
always @(posedge clk) if(probe_seen) begin
    if(data_bad) assert(!mem_la_read && !mem_la_write && !mem_valid && !cpuregs_write);
    if($past(resetn && data_bad)) assert(cpu_state==cpu_state_trap && !mem_valid);
end

// The physical array is arbitrary at reset. Snapshot a symbolic index, so
// checking the write-enable logic alone cannot conceal a damaged register.
(* anyconst *) reg [4:0] slot;
wire [31:0] contents=cpuregs[slot];
reg [31:0] captured;
always @(posedge clk) begin
    if(probe_start && (is_fence || reject_word)) captured<=contents;
    if(fence_exec || fence_done || rejected_first || rejected_stop) assert(contents==captured);
end
always @(posedge clk) if(probe_seen && $past(resetn)) begin
    if(cpu_state==cpu_state_trap) assert(contents==$past(contents));
    if($past(link_step && branch_destination[1])) begin
       assert(reg_pc[1] && !mem_valid && contents==$past(contents));
    end
    if($past(link_step && !branch_destination[1] && latched_rd==slot)) assert(contents==$past(reg_pc)+4);
end
