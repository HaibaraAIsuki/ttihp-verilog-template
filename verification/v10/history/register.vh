// SPDX-License-Identifier: Apache-2.0
reg f_first=1;
(* anyconst *) reg [4:0] f_index;
wire [31:0] f_content=f_index==0 ? 0 : cpuregs[f_index];
wire f_write=cpuregs_write && latched_rd==f_index && f_index!=0;
reg [31:0] f_value, f_operand;
reg [4:0] f_s1,f_s2;
reg f_written=0;
reg [1:0] f_gap=0;
always @(posedge clk) begin
    f_first<=0;
    if(f_first) assume(!resetn);
    if(!resetn) begin
       f_value<=f_content;
       f_written<=0; f_gap<=0;
    end else if(f_write) begin
       f_value<=cpuregs_wrdata;
       f_written<=1; f_gap<=0;
    end else if(rvfi_valid && f_gap!=3) f_gap<=f_gap+1;
    if(cpu_state==cpu_state_ld_rs1) begin
       f_operand<=f_value;
       f_s1<=decoded_rs1; f_s2<=decoded_rs2;
    end
    if(!f_first) begin
       assert($onehot(cpu_state) && cpu_state!=cpu_state_ld_rs2);
       assert(!irq_state);
       if(!trap && (mem_state==1 || mem_state==2)) assert(mem_valid);
       if(cpu_state==cpu_state_shift) assert(!mem_do_rinst);
       if(mem_do_wdata || mem_do_rdata || (cpu_state==cpu_state_fetch && decoder_trigger)) begin
           assert(!instr_retirq);
           if(instr_jalr) assert(!is_lb_lh_lw_lbu_lhu && !is_sb_sh_sw);
       end
       if(mem_do_wdata) assert(cpu_state==cpu_state_stmem || cpu_state==cpu_state_trap);
       if(mem_do_rdata) assert(cpu_state==cpu_state_ldmem || cpu_state==cpu_state_trap);
       if(cpu_state==cpu_state_ld_rs1 && !mem_do_prefetch) assert(instr_jalr && !is_sb_sh_sw && !is_lb_lh_lw_lbu_lhu);
       if(cpu_state==cpu_state_fetch && decoder_trigger && instr_jalr) assert(!is_sb_sh_sw && !is_lb_lh_lw_lbu_lhu);
       if(mem_state==1 && !trap) assert(mem_do_prefetch || mem_do_rinst || mem_do_rdata);
       if(mem_state==2 && !trap) assert(mem_do_wdata);
       if(cpu_state==cpu_state_fetch && decoder_trigger) assert(!mem_valid && mem_state==0);
       if(cpu_state==cpu_state_ld_rs1) assert(!mem_valid && mem_state==0);
       if(cpu_state==cpu_state_ld_rs1) begin
           assert(!mem_do_rinst && !mem_do_wdata && !mem_do_rdata);
           if(is_lb_lh_lw_lbu_lhu || is_sb_sh_sw) assert(mem_do_prefetch);
       end
       if(cpu_state==cpu_state_stmem || cpu_state==cpu_state_ldmem) begin
           assert(mem_do_prefetch==mem_do_rinst);
           if(!mem_do_prefetch) begin
              assert(mem_do_rdata || mem_do_wdata);
              assert(decoder_trigger || decoder_trigger_q || (cached_insn_rs1==decoded_rs1 && cached_insn_rs2==decoded_rs2));
              if(decoder_trigger) assert(mem_state==0 && !mem_valid);
           end
       end
       if(decoder_pseudo_trigger) assert(cached_insn_rs1==decoded_rs1 && cached_insn_rs2==decoded_rs2);
       if(cpu_state==cpu_state_fetch && decoder_trigger) assert(!mem_do_rinst && !mem_do_wdata && !mem_do_rdata);
       if(mem_valid) assert(mem_state==1 || mem_state==2);
       if(mem_state==3) assert(mem_do_prefetch);
       if (mem_do_wdata || mem_do_rdata) assert(!mem_do_rinst && !mem_do_prefetch);
       if(dbg_valid_insn && dbg_rs1val_valid && !f_s1) assert(dbg_rs1val==0);
       if(dbg_valid_insn && dbg_rs2val_valid && !f_s2) assert(dbg_rs2val==0);
       if(cpu_state==cpu_state_ld_rs1) begin
          assert(dbg_next && dbg_valid_insn && !dbg_rs1val_valid && !dbg_rs2val_valid);
          assert(dbg_insn_rs1==decoded_rs1 && dbg_insn_rs2==decoded_rs2);
       end
       assert(f_value==f_content);
       if(rvfi_rd_addr==f_index && f_index!=0) assert(rvfi_rd_wdata==f_value);
       if(rvfi_valid && !rvfi_trap) cover(rvfi_rd_addr==f_index && f_index!=0 && rvfi_rs1_addr==f_index && rvfi_rd_wdata!=rvfi_rs1_rdata);
       if(decoded_rs1==f_index) assert(cpuregs_rs1==f_value);
       if(decoded_rs2==f_index) assert(cpuregs_rs2==f_value);
       if(dbg_rs1val_valid && dbg_valid_insn && f_s1==f_index) assert(dbg_rs1val==f_operand);
       if(dbg_rs2val_valid && dbg_valid_insn && f_s2==f_index) assert(dbg_rs2val==f_operand);
       if(dbg_rs1val_valid && dbg_valid_insn) assert(dbg_insn_rs1==f_s1);
       if(dbg_rs2val_valid && dbg_valid_insn) assert(dbg_insn_rs2==f_s2);
       if(rvfi_valid && !rvfi_trap) begin
          if(rvfi_rs1_addr==f_index && f_index!=0) assert(rvfi_rs1_rdata==f_operand);
          if(rvfi_rs2_addr==f_index && f_index!=0) assert(rvfi_rs2_rdata==f_operand);
          if(rvfi_rs1_addr==0) assert(rvfi_rs1_rdata==0);
          if(rvfi_rs2_addr==0) assert(rvfi_rs2_rdata==0);
          cover(f_written && rvfi_rs1_addr==f_index && rvfi_rs2_addr==f_index && f_operand!=0 && f_gap<=1);
          cover(f_written && rvfi_rs1_addr==f_index && f_gap>=2 && f_operand!=0);
       end
    end
end
