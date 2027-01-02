// SPDX-License-Identifier: Apache-2.0
// Track instruction response and PC independently of predecode, writeback or RVFI.
reg probe_seen=0,probe_ack=0,probe_have=0,probe_start=0;
reg [31:0] probe_addr,probe_code,probe_pc,probe_instruction;
wire [31:0] op=probe_instruction,pc=probe_pc;
wire [2:0] f=op[14:12];
wire [6:0] hi=op[31:25];
`include "model.vh"
wire received = mem_valid && mem_ready && mem_instr;
always @(posedge clk) begin
    probe_seen<=1;
    if(!probe_seen) assume(!resetn);
    probe_ack<=resetn && mem_valid && !probe_ack;
    if(probe_seen) assume(mem_ready==probe_ack);
    if(resetn && received)begin
        probe_code<=mem_rdata;
        probe_addr<=mem_addr;
        probe_have<=1;
    end
    probe_start<=resetn && launch_next_insn;
    if(launch_next_insn)begin
        probe_have<=0;
        probe_pc<=probe_addr;
        probe_instruction<=probe_code;
    end
    if(!resetn) probe_have<=0;
    if(probe_seen) begin
        assert($onehot(cpu_state) && cpu_state!=cpu_state_ld_rs2);
        assert(!irq_active && !irq_state && !pcpi_valid && !dbg_irq_call && !dbg_irq_enter);
        if(trap)assert(cpu_state==cpu_state_trap && !cpuregs_write && (!mem_valid || mem_instr));
        if(cpu_state==cpu_state_ld_rs1 || cpu_state==cpu_state_shift) assert(!latched_branch);
        if(mem_valid)assert(mem_state==1 || mem_state==2);
        if(mem_ready) assert(mem_valid);
        if(!trap) assert(mem_valid==(mem_state==1 || mem_state==2));
        if(cpu_state!=cpu_state_fetch && cpu_state!=cpu_state_trap)begin
            assert(dbg_valid_insn && !decoder_pseudo_trigger);
            if(decoder_trigger) assert((mem_do_rdata || mem_do_wdata) && mem_state==0);
        end
        if(cpu_state==cpu_state_exec || cpu_state==cpu_state_ldmem || cpu_state==cpu_state_stmem)begin
            assert(mem_do_prefetch==mem_do_rinst && mem_state!=3);
            if(cpu_state==cpu_state_exec && is_beq_bne_blt_bge_bltu_bgeu)assert(mem_do_rinst);
        end
        if(decoder_pseudo_trigger)assert(decoder_trigger);
        if(mem_state==1 && !trap)assert(mem_instr==(mem_do_rinst || mem_do_prefetch));
        if(mem_state==3)begin
            assert(mem_do_prefetch && !mem_valid);
            assert(probe_have && probe_code==mem_rdata_q && probe_code==next_insn_opcode);
            if(cpu_state==cpu_state_shift) assert(probe_addr==reg_next_pc);
        end
        if(probe_have) assert(!probe_addr[1:0]);
        if(mem_valid && mem_instr) assert(!mem_wstrb && !mem_addr[1:0]);
        if(!dbg_valid_insn && !trap)assert(!rvfi_rd_addr && !rvfi_rd_wdata);
        if(cpu_state==cpu_state_shift)begin
            assert(dbg_valid_insn && mem_do_prefetch && !mem_do_rinst);
            assert(!decoder_trigger && !decoder_pseudo_trigger && !do_waitirq);
        end
        if(mem_state==2 && !trap) assert(mem_do_wdata);
        if(mem_state==1 && !trap) assert(mem_do_prefetch || mem_do_rinst || mem_do_rdata);
        if(mem_do_rdata || mem_do_wdata)assert(!mem_do_prefetch && !mem_do_rinst);
        if(mem_do_rdata)assert(cpu_state==cpu_state_ldmem || cpu_state==cpu_state_trap);
        if(mem_do_wdata)assert(cpu_state==cpu_state_stmem || cpu_state==cpu_state_trap);
        if(cpu_state==cpu_state_ld_rs1 || launch_next_insn)
            assert(!mem_valid && !mem_state && !mem_do_rinst && !mem_do_wdata && !mem_do_rdata);
        if(launch_next_insn)begin
            assert(probe_have && !received);
            assert(probe_addr==next_pc && !probe_addr[1:0]);
        end
        if(probe_start)begin
            assert(dbg_insn_addr==probe_pc && reg_pc==probe_pc);
            assert(dbg_insn_opcode==(&probe_instruction[1:0] ? probe_instruction : {16'b0,probe_instruction[15:0]}));
            assert(dbg_next && dbg_valid_insn && !dbg_rs1val_valid && !dbg_rs2val_valid);
            assert(!decoder_trigger && !decoder_pseudo_trigger);
            assert(!trap && !mem_valid && !mem_state && !mem_ready);
            assert(!mem_do_rdata && !mem_do_wdata);
            assert(!latched_store && !latched_stalu && !latched_compr && !latched_is_lb && !latched_is_lh && !latched_is_lu);
            assert(decoded_rs1==probe_instruction[19:15] && decoded_rs2==probe_instruction[24:20]);
            assert(latched_rd==probe_instruction[11:7] && decoded_rd==probe_instruction[11:7]);
            assert(dbg_insn_rs1==decoded_rs1 && dbg_insn_rs2==decoded_rs2);
            assert(cpu_state==(instr_jal ? cpu_state_fetch : cpu_state_ld_rs1));
            assert(latched_branch==instr_jal && mem_do_rinst==instr_jal);
            assert(mem_do_prefetch==(!instr_jal && !instr_jalr));
            assert(instr_jal==(probe_instruction[6:0]==7'h6f));
            assert(reg_next_pc==probe_pc+(instr_jal ? decoded_imm_j : 32'd4));
            if(legal)begin
`define BOUND(x) assert(x)
`include "contract.vh"
`undef BOUND
            end
            cached: cover(rvfi_valid && rvfi_order>=3 && decoder_pseudo_trigger_q);
            direct: cover(rvfi_valid && rvfi_order>=3 && instr_jal);
        end
    end
end
`include "rejected.vh"
// The new fetch guard can hold a fabricated incoming state with a bad
// next PC forever. Establish the source of that address in the induction.
always @(posedge clk) if(probe_seen && cpu_state!=cpu_state_trap) begin
    if(latched_branch)begin
        assert(cpu_state==cpu_state_exec || cpu_state==cpu_state_fetch);
        if(cpu_state==cpu_state_exec) assert(!latched_rd && is_beq_bne_blt_bge_bltu_bgeu);
        else assert(!decoder_trigger);
    end
    if(cpu_state!=cpu_state_fetch || decoder_trigger || (latched_branch && latched_stalu))
        assert(!reg_next_pc[1:0]);
    if(cpu_state!=cpu_state_fetch || decoder_trigger || latched_branch) assert(!reg_pc[1:0]);
    if(mem_state==2)assert(!mem_instr);
    if(mem_valid && mem_instr && !latched_branch) assert(mem_addr=={reg_next_pc[31:2],2'b00});
end
