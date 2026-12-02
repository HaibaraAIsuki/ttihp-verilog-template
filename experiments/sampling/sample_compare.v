`default_nettype none

// Inputs are synchronous. Each event produces a comparison two edges later.
module sample_compare (
    input  wire clk,
    input  wire rst_n,
    input  wire sample_event,
    input  wire data_in,
    output reg  result_valid,
    output reg  captured,
    output reg  late
);
    reg [1:0] events;
    reg [1:0] samples;

    always @(posedge clk) begin
        if (!rst_n) begin
            events       <= 0;
            samples      <= 0;
            result_valid <= 0;
            captured     <= 0;
            late         <= 0;
        end else begin
            events       <= {events[0], sample_event};
            samples      <= {samples[0], data_in};
            result_valid <= events[1];
            if (events[1]) begin
                captured <= samples[1];
                late     <= data_in;
            end
        end
    end
endmodule
