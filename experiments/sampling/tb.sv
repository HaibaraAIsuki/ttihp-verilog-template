`timescale 1ns/1ps
module tb;
    reg clk = 0;
    reg rst_n, sample_event, data_in;
    wire result_valid, captured, late;
    sample_compare dut (.*);

    task automatic tick(input bit reset_n, trigger_sample, data,
                        input logic [2:0] expected);
        rst_n = reset_n;
        sample_event = trigger_sample;
        data_in = data;
        #10 clk = 1;
        #10 clk = 0;
        if ({result_valid, captured, late} !== expected)
            $fatal(1, "t=%0t expected %b, got %b%b%b", $time,
                   expected, result_valid, captured, late);
    endtask

    initial begin
        // Expected bits are valid, captured at event, sampled two edges later.
        tick(0, 0, 0, 3'b000);
        tick(1, 1, 1, 3'b000);
        tick(1, 0, 1, 3'b000);
        tick(1, 0, 0, 3'b110);

        // Hold high through the late sample. Previous results persist.
        tick(1, 1, 1, 3'b010);
        tick(1, 0, 1, 3'b010);
        tick(1, 0, 1, 3'b111);

        // Consecutive events on opposite data values.
        tick(1, 1, 0, 3'b011);
        tick(1, 1, 1, 3'b011);
        tick(1, 0, 1, 3'b101);
        tick(1, 0, 0, 3'b110);

        // Reset cancels an in-flight comparison and ignores a new event.
        tick(1, 1, 1, 3'b010);
        tick(0, 1, 1, 3'b000);
        tick(1, 0, 0, 3'b000);
        tick(1, 0, 0, 3'b000);
        $display("PASS: short, held, consecutive, reset");
        $finish;
    end
endmodule
