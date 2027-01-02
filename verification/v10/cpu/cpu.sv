// SPDX-License-Identifier: Apache-2.0
`default_nettype none
module test_cpu(input wire clk);
  (* anyconst *) reg [31:0] op,loadword,follower;
  (* anyconst *) reg [4:0] watch;
  reg [5:0] ticks=0;
  wire live=ticks!=0;
  reg ready=0;
  wire valid,fetch,trap;
  wire [31:0] addr,wdata;
  wire [3:0] strobe;
  wire issue=live && valid && !ready;
  wire [4:0] s1=op[19:15], s2=op[24:20], dst=op[11:7];
  wire [2:0] f=op[14:12];
  wire [6:0] hi=op[31:25];
  wire [4:0] jumper=(s1!=29 && s2!=29) ? 29 : (s1!=30 && s2!=30) ? 30 : 31;
  wire [31:0] prefix={12'd0,jumper,3'b000,5'b0,7'h67};
  wire [31:0] src1,src2,jaddr,observed;
  reg [31:0] a,b,pc,old;
  reg [3:0] ifetch=0;
  reg [31:0] response;
  wire rvalid,rtrap;
  wire [31:0] insn,pcr,pcw,rddata,rs1val,rs2val;
  wire [4:0] rd,rs1,rs2;
  wire [63:0] rorder;
  picorv32 #(.ENABLE_COUNTERS(0),.ENABLE_COUNTERS64(0)) dut(
    .clk(clk),.resetn(live),.trap(trap),.mem_valid(valid),.mem_instr(fetch),.mem_ready(ready),
    .mem_addr(addr),.mem_wdata(wdata),.mem_wstrb(strobe),.mem_rdata(response),
    .irq(0),.pcpi_wr(1'b0),.pcpi_rd(0),.pcpi_wait(1'b0),.pcpi_ready(1'b0),
    .probe_s1(s1),.probe_s2(s2),.probe_jump(jumper),.probe_watch(watch),
    .observed_s1(src1),.observed_s2(src2),.observed_jump(jaddr),.observed_watch(observed),
    .rvfi_valid(rvalid),.rvfi_order(rorder),.rvfi_insn(insn),.rvfi_trap(rtrap),
    .rvfi_pc_rdata(pcr),.rvfi_pc_wdata(pcw),.rvfi_rd_addr(rd),.rvfi_rd_wdata(rddata),
    .rvfi_rs1_addr(rs1),.rvfi_rs2_addr(rs2),.rvfi_rs1_rdata(rs1val),.rvfi_rs2_rdata(rs2val));
  always @(posedge clk) begin
    ticks<=ticks+1;
    ready<=issue;
    if(!live) begin
      a<=src1; b<=src2; old<=observed; pc<=jaddr;
      assume(jaddr[1:0]==0);
    end
    if(issue) begin
      response<=fetch ? (ifetch==0 ? prefix : ifetch==1 ? op : follower) : loadword;
      if(fetch) begin
        ifetch<=ifetch+1;
        assert(!strobe && !addr[1:0]);
        if(ifetch==0) assert(addr==0);
        if(ifetch==1) assert(addr==pc);
      end
    end
  end
  wire [6:0] opc=op[6:0];
  wire [31:0] imm={{20{op[31]}},op[31:20]};
  wire [31:0] simm={{20{op[31]}},op[31:25],op[11:7]};
  wire [31:0] bimm={{20{op[31]}},op[7],op[30:25],op[11:8],1'b0};
  wire [31:0] jimm={{12{op[31]}},op[19:12],op[20],op[30:21],1'b0};
  wire [31:0] upper={op[31:12],12'b0};
  wire is_reg=opc==7'h33 && (hi==0 || (hi==32 && (f==0 || f==5)));
  wire is_imm=opc==7'h13 && ((f!=1 && f!=5) || hi==0 || (f==5 && hi==32));
  wire is_upper=opc==7'h17 || opc==7'h37;
  wire is_load=opc==7'h03 && (f<3 || f==4 || f==5);
  wire is_store=opc==7'h23 && f<3;
  wire is_branch=opc==7'h63 && (f<2 || f>=4);
  wire is_jump=opc==7'h6f || (opc==7'h67 && f==0);
  wire is_fence=(op & 32'h0000707f)==32'h0000000f;
  wire is_sys=op==32'h00000073 || op==32'h00100073;
  wire writes=is_upper || is_reg || is_imm || is_load || is_jump;
  wire use_a=is_reg || is_imm || is_load || is_store || is_branch || opc==7'h67;
  wire use_b=is_reg || is_store || is_branch;
  wire [31:0] rhs=is_imm ? imm : b;
  wire [31:0] ea=a+(is_load ? imm : simm);
  wire [4:0] offset={ea[1:0],3'b0};
  wire [31:0] payload=loadword >> offset;
  wire [31:0] store_mask=f==0 ? 32'hff : f==1 ? 32'hffff : 32'hffffffff;
  wire [3:0] enables=(f==0 ? 4'd1 : f==1 ? 4'd3 : 4'd15)<<ea[1:0];
  wire [31:0] indirect=(a+imm)&32'hfffffffe;
  reg take;
  reg [31:0] expected;
  always @* begin
    case(f)
      0: take=a==b;
      1: take=a!=b;
      4: take=$signed(a)<$signed(b);
      5: take=$signed(a)>=$signed(b);
      6: take=a<b;
      default: take=a>=b;
    endcase
    case(f)
      0: expected=is_reg && op[30] ? a-rhs : a+rhs;
      1: expected=a<<rhs[4:0];
      2: expected=$signed(a)<$signed(rhs);
      3: expected=a<rhs;
      4: expected=a^rhs;
      5: if (op[30]) expected=$signed(a)>>>rhs[4:0]; else expected=a>>rhs[4:0];
      6: expected=a|rhs;
      default: expected=a&rhs;
    endcase
    if (is_load) case(f)
      0: expected={{24{payload[7]}},payload[7:0]};
      1: expected={{16{payload[15]}},payload[15:0]};
      2: expected=payload;
      4: expected={24'd0,payload[7:0]};
      default: expected={16'd0,payload[15:0]};
    endcase
    if (is_upper) expected=opc==7'h37 ? upper : pc+upper;
    if (is_jump) expected=pc+4;
  end
  wire [31:0] npc=is_branch && take ? pc+bimm : opc==7'h6f ? pc+jimm : opc==7'h67 ? indirect : pc+4;
  wire [4:0] dest=writes ? dst : 0;
  wire target=rvalid && rorder==1;
  reg completed=0,got_data=0,got_jump=0;
  reg [31:0] last_fetch;
  always @(posedge clk) begin
    if(!live) begin
`ifdef GOALS
       assume(is_reg || is_imm || is_load || is_store || is_branch || is_jump || is_sys || is_fence || is_upper);
`elsif NEGATIVE
       assume(op==32'h00100093); // ADDI x1, x0, 1
`elsif ALU
       assume((is_reg || is_imm) && f!=1 && f!=5);
`elsif SHIFT
       assume((is_reg || is_imm) && (f==1 || f==5));
`elsif MEMORY
       assume(is_load || is_store);
`elsif CONTROL
       assume(is_branch || is_jump);
`elsif OTHER
       assume(is_sys || is_fence || is_upper);
`endif
    end
    if (ticks==1) begin
       if(is_load || is_store) begin
         if(f==1 || f==5) assume(!ea[0]);
         if(f==2) assume(!ea[1:0]);
       end
       assume(!npc[1:0]);
    end
    if(live && !completed) begin
      if(issue && fetch) last_fetch<=addr;
      if(issue && !fetch) begin
        assert((is_load || is_store) && !got_data);
        assert(addr=={ea[31:2],2'b00});
        assert(strobe==(is_store ? enables : 0));
        if(is_store) assert(((wdata>>offset)&store_mask)==(b&store_mask));
        got_data<=1;
      end
      if(!is_sys) assert(!trap);
      if(rvalid && rorder==0) begin
        assert(!rtrap && !got_jump && insn==prefix && pcr==0 && pcw==pc && rd==0 && observed==old);
        got_jump<=1;
      end
      if(target) begin
         completed<=1;
         assert(got_jump && insn==op && pcr==pc);
         assert(rtrap==is_sys);
         assert(got_data==(is_load || is_store));
         if(!is_sys) begin
           assert(pcw==npc && last_fetch==npc);
           assert(rd==dest);
           `ifdef NEGATIVE
           assert(rddata==2); // intentionally wrong
`else
           assert(rddata==(dest==0 ? 0 : expected));
`endif
           if(use_a) assert(rs1==s1 && rs1val==a);
           if(use_b) assert(rs2==s2 && rs2val==b);
         end
         assert(observed==((watch!=0 && watch==dest) ? expected : old));
      end
    end
`ifdef GOALS
`include "goals.vh"
`endif
    if(ticks==31) assert(completed || target);
  end
endmodule
