// SPDX-License-Identifier: Apache-2.0
// Start after an arbitrary legal dispatch. Contract is proved in observe.vh.
(* anyconst *) reg [31:0] op,pc;
(* anyconst *) reg [4:0] watch;
reg [31:0] a,b,old,loadword,last_fetch;
reg [4:0] tick=0;
reg seen_request=0,seen_reply=0,seen_write=0,got_retire=0;
reg record_fetch=0,f_ack=0,had_launch,had_trap;
wire [2:0] f=op[14:12];
wire [6:0] hi=op[31:25];
`include "model.vh"
`include "effect.vh"
wire bad_alignment=(is_load || is_store) &&
       (((f==1 || f==5) && ea[0]) || (f==2 && |ea[1:0]));
wire misdirect=(is_jump || is_branch) && |npc[1:0];
wire fault_target=is_sys || bad_alignment || misdirect;
wire need_mem=(is_load || is_store) && !bad_alignment;
wire [31:0] content=watch ? cpuregs[watch] : 0;
wire commit = rvfi_valid && tick!=0;
always @(posedge clk)begin
    assume(resetn);
    assume(mem_ready==f_ack);
    f_ack<=mem_valid && !f_ack;
    tick<=tick+1;
    had_launch<=launch_next_insn;
    had_trap<=trap;
    if(!tick)begin
        assume(legal && !pc[1:0]);
`define BOUND(x) assume(x)
`include "contract.vh"
`undef BOUND
        a<=s1 ? cpuregs[s1] : 0;
        b<=s2 ? cpuregs[s2] : 0;
        old<=content;
    end
    if(tick==1)begin
        // Partition opcode classes without assuming operands or destinations.
`ifdef ALU
        assume((is_reg || is_imm) && f!=1 && f!=5);
`elsif SHIFT
        assume((is_reg || is_imm) && (f==1 || f==5));
`elsif DATA
        assume(is_load || is_store);
`elsif CONTROL
        assume((is_jump || is_branch) && npc[1:0]==0);
`elsif MISDIRECT
        assume(misdirect);
`elsif OTHER
        assume(is_upper || is_sys || is_fence);
`endif
    end
    if(!got_retire)begin
        if(tick)assert(rvfi_valid==(had_launch || had_trap));
        if(commit)assert(!(mem_valid && !mem_instr));
        if(!commit)begin
            if(mem_valid && !mem_instr && !mem_ready)begin
                assert(need_mem && !seen_request);
                assert(mem_addr=={ea[31:2],2'b00});
                assert(mem_wstrb==(is_store ? enables : 0));
                if(is_store) assert(((mem_wdata >> offset)&store_mask)==(b&store_mask));
                seen_request<=1;
            end
            if(mem_valid && !mem_instr && mem_ready)begin
                assert(need_mem && seen_request && !seen_reply);
                loadword<=mem_rdata;
                seen_reply<=1;
            end
            if(mem_valid && mem_instr && mem_ready)begin
                assert(mem_wstrb==0);
                last_fetch<=mem_addr;
                record_fetch<=1;
            end
            if(cpuregs_write && latched_rd!=0)begin
                assert(!seen_write && !fault_target && latched_rd==dest);
                if(tick!=0)assert(cpuregs_wrdata==expected);
                seen_write<=1;
            end
            if(!fault_target && tick!=0) assert(!trap);
        end else begin
            assert(rvfi_insn==op && rvfi_pc_rdata==pc);
            assert(rvfi_trap==fault_target);
            assert(seen_request==need_mem && seen_reply==need_mem);
            if(fault_target)begin
                assert(had_trap && !had_launch && trap);
            end else begin
                assert(had_launch && !had_trap && reg_pc==npc);
                assert(record_fetch && last_fetch==npc && rvfi_pc_wdata==npc);
                assert(rvfi_rd_addr==dest && rvfi_rd_wdata==(dest==0 ? 0 : expected));
                if(use_a) assert(rvfi_rs1_addr==s1 && rvfi_rs1_rdata==a);
                if(use_b) assert(rvfi_rs2_addr==s2 && rvfi_rs2_rdata==b);
            end
            assert(seen_write==(!fault_target && dest!=0));
            assert(content==((!fault_target && watch && watch==dest) ? expected : old));
            got_retire<=1;
        end
    end
`ifdef GOALS
`include "goals.vh"
`endif
    if(tick==14) assert(got_retire || commit);
end
