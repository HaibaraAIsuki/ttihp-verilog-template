// SPDX-License-Identifier: Apache-2.0
reg f_seen=0;
wire f_shift=cpu_state==cpu_state_shift;
wire f_left=instr_sll || instr_slli;
wire f_sign=instr_sra || instr_srai;
wire f_right=instr_srl || instr_srli;
wire [2:0] f_size=reg_sh>=4 ? 4 : 1;
wire signed [31:0] f_signed=reg_op1;
wire [31:0] f_sra=f_signed >>> f_size;
// Independent alignment rule on the unrounded effective address.
// Both look-ahead and registered data accesses must be absent even if
// mem_ready is adversarial. A later reset may interrupt the trap.
wire f_data = mem_do_rdata || mem_do_wdata;
wire f_mis = f_data && ((reg_op1[0] && mem_wordsize<2) ||
                       (reg_op1[1] && !mem_wordsize));
always @(posedge clk) begin
  f_seen<=1;
  if(!f_seen) assume(!resetn);
  if(f_seen) begin
    if(f_mis) begin
       assert(!mem_la_read && !mem_la_write && !mem_valid);
    end
    if($past(resetn && f_mis)) begin
       assert(!mem_valid && cpu_state==cpu_state_trap);
    end
    if(mem_do_rdata || mem_do_wdata) begin
      assert(!mem_do_rinst && !mem_do_prefetch && !(mem_do_rdata && mem_do_wdata));
      assert(mem_wordsize!=3);
    end
    if(mem_do_wdata) assert(cpu_state==cpu_state_stmem || cpu_state==cpu_state_trap);
    if(mem_do_rdata) assert(cpu_state==cpu_state_ldmem || cpu_state==cpu_state_trap);
    if(mem_valid) begin
       assert((mem_state==1)==(mem_wstrb==0));
       if(mem_wstrb)
          assert(mem_wstrb==15 || mem_wstrb==12 || mem_wstrb==3 || $onehot(mem_wstrb));
    end
    if (mem_valid && mem_wstrb) begin
       if($onehot(mem_wstrb)) assert(mem_wdata=={4{mem_wdata[7:0]}});
       if(mem_wstrb==12 || mem_wstrb==3) assert(mem_wdata[31:16]==mem_wdata[15:0]);
    end
    if(f_shift) assert($onehot({f_left,f_right,f_sign}));
    if($past(resetn && f_shift)) begin
        if(!$past(reg_sh)) assert(cpu_state==cpu_state_fetch && reg_out==$past(reg_op1));
        else begin
           assert(f_shift);
           assert({f_left,f_right,f_sign}==$past({f_left,f_right,f_sign}));
           if(f_left) assert(reg_op1==$past(reg_op1 << f_size));
           if(f_right) assert(reg_op1==$past(reg_op1 >> f_size));
           if(f_sign) assert(reg_op1==$past(f_sra));
           assert(reg_sh==$past(reg_sh)-($past(reg_sh)>=4 ? 4 : 1));
        end
    end
  end
end

// Strengthen induction with facts about the prefetched instruction. For a
// data access the prefetch may complete while the data request is pending.
// The decoder's pseudo-trigger reuses that decode once the data returns.
// None of these facts is an assumption about the instruction stream.
wire f_first_load = cpu_state==cpu_state_ldmem && !mem_do_rdata;
wire f_first_store = cpu_state==cpu_state_stmem && !mem_do_wdata;
wire f_loadclass = $onehot({instr_lb,instr_lbu,instr_lh,instr_lhu,instr_lw});
wire f_storeclass = $onehot({instr_sb,instr_sh,instr_sw});
wire f_shiftclass = $onehot({f_left,f_right,f_sign});
always @(posedge clk) if(f_seen) begin
    if(f_first_load) assert(f_loadclass);
    if(f_first_store) assert(f_storeclass);
    if(cpu_state!=cpu_state_fetch && cpu_state!=cpu_state_trap) begin
        if(decoder_trigger) assert(f_data && !decoder_pseudo_trigger && mem_state==0);
        if(cpu_state==cpu_state_stmem || cpu_state==cpu_state_ldmem)
            assert(mem_do_rinst==mem_do_prefetch);
        if(cpu_state==cpu_state_ld_rs1 || cpu_state==cpu_state_shift)
            assert(!mem_do_rinst);
    end
    if(mem_state==1 && !trap) assert(mem_do_prefetch || mem_do_rinst || mem_do_rdata);
    if(mem_state==2 && !trap) assert(mem_do_wdata);
    if(!trap) assert(mem_valid==(mem_state==1 || mem_state==2));
    if(f_first_load || f_first_store) begin
        assert(f_first_load==is_lb_lh_lw_lbu_lhu && f_first_store==is_sb_sh_sw);
        assert(!instr_jal && !instr_jalr && !instr_retirq);
    end
    if(cpu_state==cpu_state_ld_rs1 || (decoder_trigger && decoder_pseudo_trigger) ||
       (f_data && !decoder_trigger && cpu_state!=cpu_state_trap)) begin
        if(!instr_trap && is_lb_lh_lw_lbu_lhu) assert(f_loadclass);
        if(!instr_trap && is_sb_sh_sw) assert(f_storeclass);
        if(is_sll_srl_sra || is_slli_srli_srai) assert(f_shiftclass);
        if(is_lb_lh_lw_lbu_lhu || is_sb_sh_sw) begin
            assert(!instr_jal && !instr_jalr && !instr_retirq);
            assert(!(is_lb_lh_lw_lbu_lhu && is_sb_sh_sw));
            if(cpu_state==cpu_state_ld_rs1) assert(mem_do_prefetch);
        end
    end
    if(decoder_pseudo_trigger) begin
        assert(decoder_trigger);
        assert(cpu_state==cpu_state_fetch || cpu_state==cpu_state_trap);
    end
end

// With arbitrary memory waits, word-aligned jumps must still link. A target
// that is only halfword aligned traps before changing the link register.
// Compute bit 1 of the actual destination independently of write permission.
wire [31:0] f_jump_addr = !latched_store ? reg_next_pc :
                          latched_stalu ? alu_out_q : reg_out;
wire f_link_slot=cpu_state==cpu_state_fetch && latched_branch && |latched_rd;
always @(posedge clk) if(f_seen) begin
    if(f_link_slot) begin
        assert(!latched_store || latched_stalu);
        assert(cpuregs_write==!f_jump_addr[1]);
        if(cpuregs_write)assert(cpuregs_wrdata==reg_pc+4);
    end
    if($past(resetn && f_link_slot && f_jump_addr[1])) begin
        assert(reg_pc[1] && !cpuregs_write);
    end
end

// Inductive facts about the link slot. Without these, induction can start
// with a live load or store carrying branch state from an unrelated decode.
// During a taken conditional branch EXEC may wait with the flag set, but
// the destination has already been cleared. Compression is known off only
// once an instruction has actually been decoded.
always @(posedge clk) if(f_seen && cpu_state!=cpu_state_trap) begin
    if(latched_branch) begin
        assert(cpu_state==cpu_state_fetch || cpu_state==cpu_state_exec);
        if(cpu_state==cpu_state_exec) assert(!latched_rd && is_beq_bne_blt_bge_bltu_bgeu);
        if(cpu_state==cpu_state_fetch) assert(!decoder_trigger);
    end
    if(cpu_state!=cpu_state_fetch || decoder_trigger)
        assert(!compressed_instr);
    if(cpu_state!=cpu_state_fetch || f_link_slot)
        assert(!latched_compr);
    if(cpu_state!=cpu_state_fetch || decoder_trigger || (f_link_slot && latched_stalu))
        assert(reg_next_pc[1:0]==0);
    if(cpu_state!=cpu_state_fetch || decoder_trigger || f_link_slot)
        assert(reg_pc[1:0]==0);
    if(cpu_state==cpu_state_fetch && reg_pc[1])
        assert(mem_do_rinst && !decoder_trigger);
    if(cpu_state==cpu_state_exec && instr_jalr && !is_beq_bne_blt_bge_bltu_bgeu)
        assert(!mem_do_rinst && !mem_do_prefetch);
end

// During normal decode the early and late flags may span two words for
// one cycle. Only test the pair after the late decode or during replay.
wire f_first_decode=decoder_trigger && !decoder_pseudo_trigger;
wire f_fetching=mem_do_prefetch || mem_do_rinst;
wire f_misdirect=f_fetching && next_pc[1];
always @(posedge clk) if(f_seen) begin
    if(f_first_decode && cpu_state!=cpu_state_trap)
        assert(instr_jalr==(mem_rdata_q[6:0]==7'h67 && !mem_rdata_q[14:12]));
    if(!f_first_decode && cpu_state!=cpu_state_trap)
        assert(!(instr_fence && instr_jalr));
    if(cpu_state==cpu_state_exec && instr_fence)begin
        assert(!latched_branch && !is_beq_bne_blt_bge_bltu_bgeu);
        assert(!cpuregs_write && !f_data);
    end
    if($past(resetn && cpu_state==cpu_state_exec && instr_fence))
        assert(!latched_store && !latched_branch && !cpuregs_write && !f_data);
    if(f_fetching && !mem_state && cpu_state!=cpu_state_trap)begin
        assert(ppe_fetch_request==!next_pc[1]);
        assert(!mem_la_write && (mem_la_read==(resetn && !next_pc[1])));
    end
    if($past(resetn && f_misdirect && !mem_state))
        assert(!mem_valid);
    if(f_first_decode && cpu_state!=cpu_state_trap)
        assert(is_beq_bne_blt_bge_bltu_bgeu==(mem_rdata_q[6:0]==7'h63));
    if(!f_first_decode && cpu_state!=cpu_state_trap)
        assert(!(instr_fence && is_beq_bne_blt_bge_bltu_bgeu));
end
