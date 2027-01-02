// SPDX-License-Identifier: Apache-2.0
reg f_first=1, f_have_pc=0;
reg [31:0] f_pc;
always @(posedge clk) begin
  f_first<=0;
  if(f_first) assume(!resetn);
  if(!resetn) f_have_pc<=0;
  else if(rvfi_valid) begin
     f_have_pc<=!rvfi_trap;
     f_pc<=rvfi_pc_wdata;
  end
  if(!f_first) begin
    assert(!dbg_irq_call && !dbg_irq_enter && !irq_state);
    if(f_have_pc) begin
       assert(rvfi_valid || f_pc==dbg_insn_addr);
       if(rvfi_valid) assert(f_pc==rvfi_pc_rdata);
       if(!rvfi_valid) assert(dbg_valid_insn);
    end
    cover(f_have_pc && rvfi_valid && !rvfi_trap && rvfi_pc_wdata!=rvfi_pc_rdata+4);
    cover(f_have_pc && rvfi_valid && rvfi_trap);
    cover(f_have_pc && rvfi_valid && rvfi_order>=2 && !rvfi_trap);
  end
end
