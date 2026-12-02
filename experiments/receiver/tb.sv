`timescale 1ns/1ps
module tb;
    reg clk = 0;
    always #10 clk = !clk;
    reg write_cmd = 0;
    reg [31:0] command, expected;
    wire [31:0] status;
    fixture dut(.*);
    integer fd, count = 0, cycles;
    string path;
    initial begin
        if (!$value$plusargs("vectors=%s", path)) $fatal(1, "Missing vectors");
        fd = $fopen(path, "r");
        if (!fd) $fatal(1, "Cannot open vectors");
        while ($fscanf(fd, "%h %h", command, expected) == 2) begin
            write_cmd = 1;
            @(negedge clk);
            write_cmd = 0;
            if (expected != 0) begin
                cycles = 0;
                while (status[8] && cycles < 60000) begin
                    @(negedge clk);
                    cycles = cycles + 1;
                end
                if (status !== expected)
                    $fatal(1, "case %d got %h expected %h", count, status, expected);
                count = count + 1;
            end
        end
        if (count != 776) $fatal(1, "Incomplete vector set");
        $display("PASS %0d simulation comparisons", count);
        $finish;
    end
endmodule
