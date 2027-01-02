// SPDX-License-Identifier: Apache-2.0
// One candidate after a delayed load or store. No RVFI or direct state setup.
`timescale 1ns/1ps
`default_nettype none
module controller;
    reg clk=0, rst_n=0, ack=0;
    wire trap, valid, fetch;
    wire [31:0] addr, wd;
    wire [3:0] be;
    reg [31:0] resp=0, insn;
    integer age=0, delay_q=0, id=0, wr=0, transfers=0, candidates=0, fd, ok;
    integer fence, fences=0, traps=0;
    reg [4:0] load_wait=0, store_wait=0;
    reg waiting=0;
    reg [36:0] held;
    picorv32 #(.ENABLE_COUNTERS(0), .ENABLE_COUNTERS64(0)) cpu(
        .clk(clk), .resetn(rst_n), .trap(trap), .mem_valid(valid), .mem_instr(fetch),
        .mem_ready(ack), .mem_addr(addr), .mem_wdata(wd), .mem_wstrb(be), .mem_rdata(resp),
        .irq(32'b0), .pcpi_wr(1'b0), .pcpi_rd(32'b0), .pcpi_wait(1'b0), .pcpi_ready(1'b0));
    always #1 clk=~clk;

    always @(posedge clk) begin
        if (!rst_n) begin
            age<=0;
            ack<=0;
            wr<=0;
            transfers<=0;
            candidates<=0;
            delay_q<=0;
            waiting<=0;
        end else begin
            age<=age+1;
            if (age>110) $fatal(1,"timeout at %08x",insn);
            if (waiting && (valid!==1 || {addr,be,fetch}!==held))
                $fatal(1,"lost outstanding request at %08x",insn);
            waiting<=valid && !ack;
            held<={addr,be,fetch};
            ack<=0;
            if (valid && !ack) begin
                if ((^{addr,fetch,be})===1'bx) $fatal(1,"unknown request at %08x",insn);
                if (!fetch && (transfers!=0 || addr!==256 || be!==(id[0] ? 4'hf : 4'd0) ||
                               (id[0] && wd!==85)))
                    $fatal(1,"unexpected data request %08x address %08x strobe %x",insn,addr,be);
                if (delay_q<(id+addr[4:2])%5) begin
                    delay_q<=delay_q+1;
                end else begin
                    delay_q<=0;
                    ack<=1;
                    if (!fetch) begin
                        if (id[0]) store_wait[delay_q]<=1;
                        else load_wait[delay_q]<=1;
                        transfers<=transfers+1;
                        resp<=32'h89abcdef;
                    end else begin
                        if (be!==0) $fatal(1,"fetch strobe");
                        case (addr)
                            0: resp<=32'h05500093; // x1 = 85
                            4: resp<=32'h02a00f93; // x31 = 42
                            8: resp<=id[0] ? 32'h10102023 : 32'h10002003; // SW x1 or LW x0
                            12: begin
                                resp<=insn;
                                candidates<=candidates+1;
                            end
                            16: resp<=32'h00108093; // dependent ADDI x1,x1,1
                            default: resp<=32'h00100073; // EBREAK
                        endcase
                    end
                end
            end
            if (cpu.cpuregs_write && cpu.latched_rd!=0) begin
                wr<=wr+1;
                if (!((wr==0 && cpu.latched_rd===1 && cpu.cpuregs_wrdata===85) ||
                      (wr==1 && cpu.latched_rd===31 && cpu.cpuregs_wrdata===42) ||
                      (wr==2 && fence && cpu.latched_rd===1 && cpu.cpuregs_wrdata===86)))
                    $fatal(1,"unexpected writeback %08x x%0d=%08x",insn,cpu.latched_rd,cpu.cpuregs_wrdata);
            end
        end
    end

    initial begin
        fd=$fopen("vectors.txt","r");
        if (!fd) $fatal(1,"missing vectors");
        ok=$fscanf(fd,"%h %d\n",insn,fence);
        while (ok==2) begin
            repeat (2) @(negedge clk);
            rst_n=1;
            while (trap!==1) @(negedge clk);
            repeat (3) @(negedge clk);
            if (trap!==1 || candidates!==1 || transfers!==1 ||
                wr!==2+fence || cpu.cpuregs[1]!==85+fence || cpu.cpuregs[31]!==42 ||
                cpu.reg_pc!==(fence ? 20 : 12))
                $fatal(1,"retirement %08x writes %0d data %0d PC %08x",insn,wr,transfers,cpu.reg_pc);
            if (fence) fences=fences+1;
            else traps=traps+1;
            rst_n=0;
            id=id+1;
            ok=$fscanf(fd,"%h %d\n",insn,fence);
        end
        if (load_wait!==31 || store_wait!==31) $fatal(1,"missing delay classes");
        $display("PASS %0d words %0d fences %0d trapping candidates",id,fences,traps);
        $finish;
    end
endmodule
`default_nettype wire
