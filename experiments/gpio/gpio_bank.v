`default_nettype none

// Candidate bidirectional bank. The controller holds active low for at
// least one clock between programs. Only pin_in is asynchronous.
module gpio_bank (
    input wire clk,
    input wire reset,
    input wire active,
    input wire [7:0] open_drain_cfg,
    input wire commit,
    input wire [7:0] mask,
    input wire [7:0] value,
    input wire [7:0] enable,
    input wire [7:0] pin_in,
    output reg [7:0] pin_out,
    output reg [7:0] pin_oe,
    output wire [7:0] sample,
    output wire sample_valid
);
    reg [7:0] open_drain;
    (* ASYNC_REG = "TRUE" *) reg [7:0] first, second;
    reg [1:0] valid;
    assign sample = second;
    assign sample_valid = valid[1];

    always @(posedge clk) begin
        first <= pin_in;
        second <= first;
        if (reset || !active) begin
            valid <= 0;
            pin_oe <= 0;
            pin_out <= 0;
            open_drain <= reset ? 8'hff : open_drain_cfg;
        end else begin
            valid <= {valid[0], 1'b1};
            if (commit) begin
                // A high value on an open-drain line requests release.
                pin_out <= (pin_out & ~mask) | (mask & value & ~open_drain);
                pin_oe <= (pin_oe & ~mask) | (mask & enable & ~(open_drain & value));
            end
        end
    end

`ifdef FORMAL
    reg [1:0] history = 0;
    integer i;
    always @(posedge clk) begin
        history <= {history[0], 1'b1};
        if (!history[0]) assume(reset);
        if (history[0]) begin
            assert((pin_out & open_drain) == 0);
            if ($past(reset || !active)) begin
                assert(pin_out == 0 && pin_oe == 0 && !sample_valid);
                assert(open_drain == ($past(reset) ? 8'hff : $past(open_drain_cfg)));
            end else begin
                assert(open_drain == $past(open_drain));
                for (i = 0; i < 8; i = i + 1) begin
                    if (!$past(commit && mask[i])) begin
                        assert(pin_out[i] == $past(pin_out[i]));
                        assert(pin_oe[i] == $past(pin_oe[i]));
                    end else if (open_drain[i]) begin
                        assert(pin_oe[i] == $past(enable[i] && !value[i]));
                    end else begin
                        assert(pin_out[i] == $past(value[i]));
                        assert(pin_oe[i] == $past(enable[i]));
                    end
                end
            end
        end
        if (history[1]) begin
            assert(sample_valid == ($past(active && !reset) && $past(active && !reset, 2)));
            if (sample_valid) assert(sample == $past(pin_in, 2));
            cover(sample_valid && open_drain[0] && $past(pin_oe[0]) && !pin_oe[0]);
            cover(sample_valid && pin_out[1] && pin_oe[1]);
        end
    end
`endif
endmodule
