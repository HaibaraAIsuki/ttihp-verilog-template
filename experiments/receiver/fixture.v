`default_nettype none

// Test fixture only. The host supplies chronological waveform bits, LSB first.
module fixture (
    input wire clk, write_cmd,
    input wire [31:0] command,
    output wire [31:0] status
);
    wire [3:0] op = command[31:28];
    wire _unused = &{1'b0, command[27:21]};
    wire reset = write_cmd && op == 1;
    wire append = write_cmd && op == 2;
    wire start = write_cmd && op == 5;
    reg [31:0] wave;
    reg [12:0] period, remaining;
    reg idle_level;
    wire running, done, fault;
    wire [7:0] result;

    always @(posedge clk) begin
        if (reset) begin
            wave <= 0;
            period <= 0;
            remaining <= 0;
            idle_level <= 0;
        end else if (start) begin
            period <= command[12:0];
            remaining <= command[12:0];
            idle_level <= command[13];
        end else if (running) begin
            if (remaining == 0) begin
                wave <= {idle_level, wave[31:1]};
                remaining <= period;
            end else
                remaining <= remaining - 1'b1;
        end else if (write_cmd) begin
            if (op == 3) wave[15:0] <= command[15:0];
            if (op == 4) wave[31:16] <= command[15:0];
        end
    end

    receiver core (.clk(clk), .reset(reset), .append(append), .start(start),
        .pin_sample(wave[0]), .word_in(command[15:0]),
        .image_length(command[20:16]), .running(running), .done(done),
        .fault(fault), .result(result));
    assign status = {16'h5050, 5'd0, fault, done, running, result};
endmodule
