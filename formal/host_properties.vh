// Independent history uses a one-hot word length and reverse bit order.
reg f_valid = 0;
reg f_reference_active, f_idle_seen, f_prior_cs, f_prior_clock;
reg [24:0] f_size;
reg [23:0] f_data;
wire [23:0] f_forward;
genvar j;
generate for (j=0;j<24;j=j+1) begin : unreverse
    assign f_forward[j] = f_data[23-j];
end endgenerate

wire f_start = f_idle_seen && f_prior_cs && !cs;
wire f_end = f_reference_active && !f_prior_cs && cs;
wire f_sample = f_reference_active && !cs && sck && !f_prior_clock;
always @(posedge clk) begin
    f_valid <= 1;
    if (!f_valid) assume(!enabled);
    if (!enabled) begin
        f_reference_active <= 0;
        f_idle_seen <= 0;
        f_prior_cs <= 0;
        f_prior_clock <= 0;
        f_size <= 0;
        f_data <= 0;
    end else begin
        f_prior_cs <= cs;
        f_prior_clock <= sck;
        if (cs) begin
            f_idle_seen <= 1;
            f_reference_active <= 0;
        end
        if (f_start) begin
            f_reference_active <= 1;
            f_size <= 1;
            f_data <= 0;
        end else if (f_sample) begin
            f_size <= f_size << 1;
            f_data <= {sync[2], f_data[23:1]};
        end
    end
    if (f_valid) begin
        assert(receiving == f_reference_active);
        assert(armed == f_idle_seen);
        assert(prev_cs == f_prior_cs && prev_sck == f_prior_clock);
        assert(!receiving || armed);
        assert(valid == f_end);
        assert(count <= 25);
        if (receiving) begin
            assert(f_size == (25'b1 << count));
            assert(f_forward == frame);
        end
        if (valid) begin
            if (f_size[24] && f_forward[23:20] == 0)
                assert(command == f_forward[19:16] && frame[15:0] == f_forward[15:0]);
            else assert(command == 15);
        end
        if ($past(enabled)) begin
            assert(meta == $past(ui_in[2:0]));
            assert(sync == $past(meta));
        end else begin
            assert(!receiving && !armed && !valid && count == 0);
            assert(meta == 0 && sync == 0);
        end
        if (!enabled) assert(uio_oe == 0);
        if ($past(valid)) assert(!valid);
        cover(enabled && valid && count == 24 && command == 2 && frame[15:0] == 16'hA55A);
        cover(enabled && valid && count == 25 && command == 15);
        cover(enabled && valid && count == 0 && command == 15);
    end
end
