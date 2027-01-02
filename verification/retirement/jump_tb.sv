// SPDX-License-Identifier: Apache-2.0
module test;
reg clk=0,rst=0,ack=0;
wire trap,req,fetch;
wire [31:0] addr;
wire [3:0] strobe;
reg [31:0] resp;
reg [31:0] cmd;
integer n=0,writes=0,data=0;
reg [31:0] expect_link;
integer num_writes;
reg [31:0] expect_pc;
wire [31:0] stop_pc=cpu.reg_pc;
always #5 clk=~clk;
picorv32 #(.ENABLE_COUNTERS(0),.ENABLE_COUNTERS64(0)) cpu(
    .clk(clk),.resetn(rst),.trap(trap),.mem_valid(req),.mem_instr(fetch),
    .mem_ready(ack),.mem_addr(addr),.mem_wstrb(strobe),.mem_rdata(resp),.irq(32'b0),
    .pcpi_wr(1'b0),.pcpi_rd(32'b0),.pcpi_wait(1'b0),.pcpi_ready(1'b0));
always @(posedge clk)begin
    n<=n+1;
    if(n==2)rst<=1;
    ack<=rst && req && !ack;
    if(rst && req && !ack) begin
        if(!fetch || strobe!=0)data<=data+1;
        case(addr)
            0:resp<=32'h05500093; // ADDI x1, x0, 85
            4:resp<=cmd;
            default:resp<=32'h00100073;
        endcase
    end
    if(rst && cpu.cpuregs_write && cpu.latched_rd!=0)begin
        $display("write x%0d=%08x tick=%0d",cpu.latched_rd,cpu.cpuregs_wrdata,n);
        writes<=writes+1;
    end
    if(trap)begin
        $display("trap opcode=%08x x1=%08x writes=%0d data=%0d tick=%0d",cmd,cpu.cpuregs[1],writes,data,n);
        if($test$plusargs("pc="))begin
            if(!$value$plusargs("pc=%h",expect_pc) || stop_pc !== expect_pc)$fatal;
            $display("stopped at %08x",stop_pc);
        end
        if(data || cpu.cpuregs[1]!==expect_link || writes!=num_writes)$fatal;
        $finish;
    end
    if(n>=60)$fatal;
end
initial if(!$value$plusargs("cmd=%h",cmd)||!$value$plusargs("expect=%h",expect_link)||!$value$plusargs("writes=%d",num_writes))$fatal;
endmodule
