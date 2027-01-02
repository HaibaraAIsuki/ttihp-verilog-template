// SPDX-License-Identifier: Apache-2.0
// Checks use the implementation's own registered signals. No bound on ready.
reg f_seen=0;
(* anyconst *) reg [4:0] f_watched;
wire [31:0] f_reg=cpuregs[f_watched];
wire f_write=resetn && cpuregs_write && latched_rd!=0 && latched_rd==f_watched;
wire f_hold=resetn && mem_valid && !mem_ready;
wire f_shift=cpu_state==cpu_state_shift;
wire f_access=mem_do_prefetch || mem_do_rinst || mem_do_rdata || mem_do_wdata;
reg [2:0] f_stall=0;
always @(posedge clk) begin
   f_seen<=1;
   if(!f_seen) assume(!resetn);
   if (f_hold && f_stall!=7) f_stall<=f_stall+1;
   if (!f_hold) f_stall<=0;
   if(f_seen) begin
      assert($onehot(cpu_state) && cpu_state!=cpu_state_ld_rs2);
      assert(!pcpi_valid && !irq_active && !irq_state);
      assert(!dbg_irq_call && !dbg_irq_enter);
      if(!rvfi_rd_addr) assert(rvfi_rd_wdata==0);
      assert(!trap || cpu_state==cpu_state_trap);
      if($past(resetn && cpu_state==cpu_state_trap)) assert(trap);
      if(!$past(resetn)) begin
         assert(!trap && cpu_state==cpu_state_fetch && !mem_valid);
         assert(reg_pc==0 && reg_next_pc==0 && !f_access);
      end
      if($past(f_write)) assert(f_reg==$past(cpuregs_wrdata));
      else assert(f_reg==$past(f_reg));
      if(decoded_rs1==0) assert(cpuregs_rs1==0);
      if(decoded_rs2==0) assert(cpuregs_rs2==0);
      if(decoded_rs1==decoded_rs2) assert(cpuregs_rs1==cpuregs_rs2);
      if(cpuregs_write) assert(cpu_state==cpu_state_fetch && !trap);
      if($past(f_hold)) begin
         assert(mem_valid);
         assert({mem_addr,mem_instr,mem_wstrb}==$past({mem_addr,mem_instr,mem_wstrb}));
         if(mem_wstrb) assert(mem_wdata==$past(mem_wdata));
      end
      if(mem_valid) begin
         assert(mem_state==1 || mem_state==2);
         if(mem_instr) assert(!mem_wstrb);
      end
      if($past(resetn)) begin
         assert(rvfi_order==$past(rvfi_order)+$past(rvfi_valid));
         if(rvfi_valid) begin
           assert(!rvfi_intr && rvfi_mode==3 && rvfi_ixl==1);
           if(!rvfi_rd_addr) assert(rvfi_rd_wdata==0);
         end
      end else assert(!rvfi_order && !rvfi_valid);
      cover(f_stall==7 && mem_ready && mem_valid && mem_wstrb!=0);
      cover(f_stall==7 && mem_ready && mem_valid && mem_instr);
      cover(f_shift && reg_sh==31);
      cover(rvfi_valid && rvfi_order==2 && !rvfi_trap);
      cover(trap && $past(trap));
      cover(!resetn && $past(f_hold));
   end
end
