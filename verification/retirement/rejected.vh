// SPDX-License-Identifier: Apache-2.0
// Observe the complement of the *reference* instruction set, including
// short/long prefixes, independently of instr_trap or any decoder flags.
reg rejected_first=0, rejected_stop=0;
reg fence_exec=0, fence_done=0;
wire reject_word=!legal || is_sys;
wire no_data_issue=!mem_la_write && !mem_do_wdata && !mem_do_rdata &&
                   (!mem_valid || (mem_instr && !mem_wstrb));
always @(posedge clk) begin
    rejected_first<=resetn && probe_start && reject_word;
    rejected_stop<=resetn && (rejected_first || rejected_stop);
    fence_exec<=resetn && probe_start && is_fence;
    fence_done<=resetn && fence_exec;
    if(probe_seen) begin
        if(probe_start)begin
            assert(instr_trap==reject_word);
            assert(instr_fence==is_fence);
            if(reject_word || is_fence) begin
                assert(cpu_state==cpu_state_ld_rs1);
                assert(!cpuregs_write && no_data_issue);
                assert(!launch_next_insn);
            end
        end
        if(rejected_first || rejected_stop)begin
            assert(cpu_state==cpu_state_trap);
            assert(!cpuregs_write && !launch_next_insn);
            assert(no_data_issue);
            if(rejected_stop) assert(trap);
        end
        if(fence_exec || fence_done)begin
            assert(!trap && !cpuregs_write && no_data_issue);
            assert(!latched_store && !latched_branch);
            if(fence_exec) assert(cpu_state==cpu_state_exec);
            if(fence_done) assert(cpu_state==cpu_state_fetch);
        end
        if(cpu_state==cpu_state_trap)begin
            assert(!cpuregs_write && !launch_next_insn && !mem_la_write);
            assert(!mem_valid || (mem_instr && !mem_wstrb));
        end
        if($past(resetn && cpu_state==cpu_state_trap))assert(trap && cpu_state==cpu_state_trap);
        if(fence_done)begin
            FENCE_OLD_BUG: cover(op==32'h0000008f && !cpuregs_write);
            FENCE_ALL_ONES: cover(op==32'hfffF8f8f && !cpuregs_write);
            FENCE_TSO: cover(op==32'h8330000f);
            FENCE_PAUSE: cover(op==32'h0100000f);
            FENCE_EMPTY: cover(op==32'h0000000f);
        end
        if(rejected_stop && trap && !legal)begin
            BAD_ZERO: cover(op==0);
            BAD_ONES: cover(op==32'hffffffff);
            BAD_SHORT: cover(op==32'h00000001);
            BAD_LONG: cover(op==32'h0000001f);
            BAD_FENCE_I: cover(op==32'h0000100f);
            BAD_FENCE_FUNCT: cover(opc==7'h0f && f>=2);
            BAD_ECALL_RD: cover(op==32'h000000f3);
            BAD_EBREAK_RS: cover(op==32'h00108073);
            BAD_CSR: cover(op==32'hc00020f3);
            BAD_SHIFT_IMM: cover(opc==7'h13 && f==1 && hi==1);
            BAD_RIGHT_IMM: cover(opc==7'h13 && f==5 && hi==33);
            BAD_MUL: cover(opc==7'h33 && f==0 && hi==1);
            BAD_ALU: cover(opc==7'h33 && f==1 && hi==32);
            BAD_LOAD: cover(opc==7'h03 && f==3 && dst!=0);
            BAD_STORE: cover(opc==7'h23 && f==3);
            BAD_BRANCH: cover(opc==7'h63 && f==2);
            BAD_JALR: cover(opc==7'h67 && f!=0 && dst!=0);
            BAD_ATOMIC: cover(opc==7'h2f);
            BAD_CUSTOM: cover(opc==7'h0b);
            BAD_FLOAT: cover(opc==7'h53);
        end
    end
end
