`timescale 1ns/1ps

// Logical lane 0 is a test connection. The transmitter uses independent delays.
module uart_path_tb;
    reg clk = 0;
    always #10 clk = !clk;
    reg reset = 1, active = 0, append = 0, start = 0, rx = 1;
    reg [15:0] words [0:8];
    reg [15:0] word_in;
    wire [7:0] sample, result, oe;
    wire valid, done, fault;

    gpio_bank bank (.clk(clk), .reset(reset), .active(active),
        .open_drain_cfg(8'hff), .commit(1'b0), .mask(8'd0), .value(8'd0),
        .enable(8'd0), .pin_in({7'd0, rx}), .pin_out(), .pin_oe(oe),
        .sample(sample), .sample_valid(valid));
    receiver core (.clk(clk), .reset(reset), .append(append), .start(start),
        .pin_sample(sample[0]), .word_in(word_in), .image_length(5'd9),
        .running(), .done(done), .fault(fault), .result(result));

    integer cases = 0;
    task automatic frame(input integer phase_ns, input integer period_ns,
                         input reg [7:0] data);
        integer bit_index;
        begin
            @(negedge clk);
            start = 1;
            @(negedge clk);
            start = 0;
            if (done !== 0 || valid !== 1) $fatal(1, "Receiver failed to arm");
            @(posedge clk);
            #(phase_ns);
            rx = 0;
            #(period_ns);
            for (bit_index = 0; bit_index < 8; bit_index = bit_index + 1) begin
                rx = data[bit_index];
                #(period_ns);
            end
            rx = 1;
            #(period_ns);
            if ({fault, done, result, oe} !== {1'b0, 1'b1, data, 8'd0})
                $fatal(1, "phase=%0d period=%0d sent=%h received=%h fault=%b",
                       phase_ns, period_ns, data, result, fault);
            cases = cases + 1;
        end
    endtask

    string path;
    integer i, phase, period;
    initial begin
        if (!$value$plusargs("image=%s", path)) $fatal(1, "Missing UART image");
        $readmemh(path, words);
        @(negedge clk);
        reset = 0;
        append = 1;
        for (i = 0; i < 9; i = i + 1) begin
            word_in = words[i];
            @(negedge clk);
        end
        append = 0;
        active = 1;
        repeat (2) @(negedge clk);
        // Odd phase and even period avoid zero-delay races at clock edges.
        for (phase = 1; phase < 20; phase = phase + 2)
            for (period = 8506; period <= 8854; period = period + 174) begin
                frame(phase, period, 8'h00);
                frame(phase, period, 8'hff);
                frame(phase, period, 8'h55);
                frame(phase, period, 8'haa);
            end
        $display("PASS %0d UART frames through gpio_bank", cases);
        $finish;
    end
endmodule
