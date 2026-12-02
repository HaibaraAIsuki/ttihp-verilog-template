`default_nettype none

// Experimental synchronous receiver. Halt and reset before replacing an image.
module receiver (
    input wire clk, reset, append, start, pin_sample,
    input wire [15:0] word_in,
    input wire [4:0] image_length,
    output reg running, done, fault,
    output reg [7:0] result
);
    reg [15:0] program_mem [0:15];
    reg [4:0] length, pc;
    reg [3:0] samples;
    reg [12:0] elapsed;
    wire [15:0] insn = program_mem[pc[3:0]];
    wire [12:0] arg = insn[12:0];
    localparam WAIT_LOW=0, WAIT_HIGH=1, DELAY=2, SHIFT=3,
               LOOP=4, EXPECT=5, FINISH=6;

    task fail;
        begin
            running <= 0;
            done <= 0;
            fault <= 1;
        end
    endtask

    always @(posedge clk) begin
        if (reset) begin
            length <= 0;
            pc <= 0;
            running <= 0;
            done <= 0;
            fault <= 0;
            result <= 0;
            samples <= 0;
            elapsed <= 0;
        end else if (!fault) begin
            if (append) begin
                if (running || start || done || length == 16)
                    fail();
                else begin
                    program_mem[length[3:0]] <= word_in;
                    length <= length + 1'b1;
                end
            end else if (start) begin
                if (running || length == 0 || length != image_length)
                    fail();
                else begin
                    pc <= 0;
                    running <= 1;
                    done <= 0;
                    samples <= 0;
                    result <= 0;
                    elapsed <= 0;
                end
            end else if (running) begin
                if (pc >= length)
                    fail();
                else begin
                    pc <= pc + 1'b1;
                    elapsed <= 0;
                    case (insn[15:13])
                        WAIT_LOW, WAIT_HIGH: begin
                            if (pin_sample != insn[13]) begin
                                if (elapsed == arg)
                                    fail();
                                else begin
                                    elapsed <= elapsed + 1'b1;
                                    pc <= pc;
                                end
                            end
                        end
                        DELAY: if (elapsed != arg) begin
                            elapsed <= elapsed + 1'b1;
                            pc <= pc;
                        end
                        SHIFT: begin
                            if (samples == 8)
                                fail();
                            else begin
                                result <= {pin_sample, result[7:1]};
                                samples <= samples + 1'b1;
                            end
                        end
                        LOOP: begin
                            if (arg >= {8'd0, length})
                                fail();
                            else if (samples < 8)
                                pc <= arg[4:0];
                        end
                        EXPECT: if (pin_sample != arg[0]) fail();
                        FINISH: begin
                            if (samples != 8)
                                fail();
                            else begin
                                running <= 0;
                                done <= 1;
                            end
                        end
                        default: fail();
                    endcase
                end
            end
        end
    end

`ifdef FORMAL
    reg past_valid = 0;
    always @(posedge clk) begin
        past_valid <= 1;
        if (!past_valid) assume(reset);
        if (past_valid) begin
            assert(length <= 16 && samples <= 8);
            assert(!running || (length != 0 && !done && !fault));
            assert(!done || (samples == 8 && !fault));
            if ($past(reset))
                assert(length == 0 && !running && !done && !fault && result == 0);
            if ($past(!reset && running && pc >= length))
                assert(fault && !running && result == $past(result));
            if ($past(!reset && start && (length == 0 || image_length != length)))
                assert(fault && !running);
            cover(done);
            cover(fault && $past(running));
        end
    end
`endif
endmodule
