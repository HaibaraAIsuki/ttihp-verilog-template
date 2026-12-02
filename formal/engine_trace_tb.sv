`timescale 1ns/1ps
module engine_trace_tb;
    reg clk = 0;
    reg rst_n, cmd_valid;
    reg [3:0] cmd;
    reg [15:0] arg;
    reg [7:0] pin_in;
    wire [7:0] result, pin_out, pin_oe;
    wire fault, done, running;
`ifdef PPE_V3
    wire [7:0] fifo_status, fifo_head;
`endif
    ppe_engine dut (.*);
`ifdef PPE_V3
    wire [42:0] observed = {fifo_status, fifo_head, fault, done, running, result, pin_oe, pin_out};
    reg [42:0] expected;
`else
    wire [26:0] observed = {fault, done, running, result, pin_oe, pin_out};
    reg [26:0] expected;
`endif
    integer fd, reads, seq = 0;
    string vectors;
    initial begin
        if (!$value$plusargs("vectors=%s", vectors)) $fatal(1, "Missing trace");
        fd = $fopen(vectors, "r");
        if (!fd) $fatal(1, "Cannot open trace");
        reads = $fscanf(fd, "%h %h %h %h %h %h", rst_n, cmd_valid, cmd, arg, pin_in, expected);
        while (reads == 6) begin
            #5 clk = 1;
            #1;
            if (observed !== expected)
                $fatal(1, "edge=%0d expected=%h got=%h cmd=%h arg=%h", seq, expected, observed, cmd, arg);
            #4 clk = 0;
            seq = seq + 1;
            reads = $fscanf(fd, "%h %h %h %h %h %h", rst_n, cmd_valid, cmd, arg, pin_in, expected);
        end
        if (!$feof(fd) || reads > 0 || !seq) $fatal(1, "Malformed or empty trace");
        $display("PASS %0d directed and seeded reference edges", seq);
        $finish;
    end
endmodule
