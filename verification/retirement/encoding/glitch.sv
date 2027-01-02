// SPDX-License-Identifier: Apache-2.0
// Simulation-only faults in a copy of observer wires. The DUT is untouched.
`timescale 1ns/1ps
module glitch;
    initial begin
        // Relabel the real instruction fetch at PC 4 for one accepted edge.
        wait (tb.fixture.run && tb.fixture.id==16);
        while (!(tb.fixture.mon_issue && tb.fixture.mon_fetch &&
                 tb.fixture.mon_addr==4)) @(negedge tb.clk);
        force tb.fixture.mon_addr=32'h4050;
        @(posedge tb.clk);
        if (tb.fixture.dut.soc.a!==4 || !tb.fixture.dut.soc.issue ||
            !tb.fixture.dut.soc.core[0].genblk1.cpu.mem_instr)
            $fatal(1, "altered DUT request");
        @(negedge tb.clk);
        release tb.fixture.mon_addr;

        // Hide the fetch at zero. A disconnected observer must not pass.
        wait (tb.fixture.run && tb.fixture.id==17);
        while (!(tb.fixture.mon_issue && tb.fixture.mon_fetch &&
                 tb.fixture.mon_addr==0)) @(negedge tb.clk);
        force tb.fixture.mon_issue=0;
        @(negedge tb.clk);
        release tb.fixture.mon_issue;

        // Outside addresses while idle cannot count as accepted requests.
        wait (tb.fixture.run && tb.fixture.id==18 && tb.fixture.n==500);
        if (tb.fixture.mon_issue || !tb.fixture.stopped) $fatal(1, "expected idle");
        force tb.fixture.mon_addr=32'hffff_fffc;
        @(posedge tb.clk);
        if (tb.fixture.mon_issue!==0) $fatal(1, "expected idle edge");
        @(negedge tb.clk);
        release tb.fixture.mon_addr;

        // A full 8-bit count wrap with zero low 16 address bits leaves
        // only sticky error bit 5 as evidence of an outside request.
        wait (tb.fixture.run && tb.fixture.id==19 && tb.fixture.n==500);
        if (tb.fixture.mon_issue || !tb.fixture.stopped) $fatal(1, "expected idle");
        force tb.fixture.mon_issue=1;
        force tb.fixture.mon_fetch=1;
        force tb.fixture.mon_addr=32'h0001_0000;
        force tb.fixture.mon_wstrb=0;
        repeat(256) begin
            @(posedge tb.clk);
            if (tb.fixture.dut.soc.issue!==0) $fatal(1, "altered DUT issue");
        end
        @(negedge tb.clk);
        release tb.fixture.mon_issue;
        release tb.fixture.mon_fetch;
        release tb.fixture.mon_addr;
        release tb.fixture.mon_wstrb;

        // Data writes hit both the new range check and the existing data counter.
        wait (tb.fixture.run && tb.fixture.id==20 && tb.fixture.n==500);
        force tb.fixture.mon_issue=1;
        force tb.fixture.mon_fetch=0;
        force tb.fixture.mon_addr=32'h1000;
        force tb.fixture.mon_wstrb=4'hf;
        @(posedge tb.clk);
        if (tb.fixture.dut.soc.issue!==0) $fatal(1, "altered DUT issue");
        @(negedge tb.clk);
        release tb.fixture.mon_issue;
        release tb.fixture.mon_fetch;
        release tb.fixture.mon_addr;
        release tb.fixture.mon_wstrb;
        $display("GLITCH PASS");
    end
endmodule
