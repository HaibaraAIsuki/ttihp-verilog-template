// SPDX-License-Identifier: Apache-2.0
// Observe the same pre-rising-edge transactions on the original RTL.
// The pin bench sets vector i-1 before rising edge i.
`timescale 1ns/1ps
module ram_monitor;
    integer first, count, stream;
    function automatic [15:0] encode(input enable, input writing, input [9:0] addr);
        if (enable === 0) encode=0;
        else if (enable === 1) encode={writing, !writing, 4'b0, addr};
        else encode=16'bx;
    endfunction
    wire [15:0] transfer[0:5];
    `define TOP model.dut.soc
    `define BANK(M) encode(M.access, |M.strb, M.addr)
    assign transfer[0]=`BANK(`TOP.program_ram);
`ifdef PAIR
    assign transfer[1]=`BANK(`TOP.genblk3.data0);
`else
    assign transfer[1]=`BANK(`TOP.scratch.data0);
`endif
    genvar j;
    generate for(j=0; j<4; j=j+1) begin
        assign transfer[2+j]=encode(`TOP.engine[j].genblk1.p.memory_enable,
            `TOP.engine[j].genblk1.p.append_ok, `TOP.engine[j].genblk1.p.memory_addr);
    end endgenerate
    `undef TOP
    `undef BANK
    initial begin
        if (!$value$plusargs("FIRST=%d",first) || !$value$plusargs("COUNT=%d",count))
            $fatal(1,"missing activity window");
        stream=$fopen("events.txt","w");
        if (!stream) $fatal(1,"activity log");
    end
    always @(posedge model.clk) if (model.n+1>=first && model.n+1<first+count)
        $fdisplay(stream,"%04h %04h %04h %04h %04h %04h",
                  transfer[0],transfer[1],transfer[2],transfer[3],transfer[4],transfer[5]);
endmodule
