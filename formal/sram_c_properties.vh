// Treat CRC strictly as an upload-integrity check. A success authenticates
// neither origin nor subsequent physical behavior of SRAM.
`include "sram_b_properties.vh"
`ifndef PPE_LAST_WORD
// An independent linear transform was generated from Python's crc_hqx for
// each basis bit of the initial state and a big-endian word. A different
// implementation below runs the LFSR backwards to check injectivity.
wire [31:0] crc_input = {upload_crc, arg};
`include "crc_matrix.vh"
function [15:0] inverse_word;
    input [15:0] finished, data;
    reg [15:0] v, unmasked;
    integer m;
    begin
        v=finished;
        for (m=0;m<16;m=m+1) begin
            unmasked=v ^ (v[0] ? 16'h1021 : 16'h0000);
            v={v[0]^data[m],unmasked[15:1]};
        end
        inverse_word=v;
    end
endfunction
(* anyconst *) reg [3:0] corrupt_bit;
wire [15:0] corrupted_crc = update_crc(upload_crc,arg^(16'b1<<corrupt_bit));
always @(posedge clk) begin
    if (history[0]) begin
        assert(next_crc == reference_crc);
        assert(inverse_word(next_crc,arg) == upload_crc);
        assert(corrupted_crc != next_crc);
        assert(!sealed || length != 0);
        if ($past(reset_or_clear || bad_seal)) assert(!sealed && upload_crc == 16'hffff);
        else begin
            if ($past(append_ok)) assert(upload_crc == $past(reference_crc));
            else assert($stable(upload_crc));
            if ($past(good_seal)) assert(sealed);
            else assert($stable(sealed));
        end
        if ($past(bad_seal)) assert(fault && length == 0 && base == 0 && last == 255);
        assert(!sealed || !append_ok);
        if ($past(context_flush)) assert(filter_enable == 0);
        else if ($past(!fault && !running && cmd_valid && cmd == C_CONFIG))
            assert(filter_enable == $past(arg[7:4]));
        else assert($stable(filter_enable));
        if ($past(rst_n && !fault && !running && cmd_valid && cmd == C_REQUEST && arg == 0))
            assert(!fault && $stable({running,done,result,length,base,last}));
        cover($past(good_seal) && sealed && length != 0);
        cover($past(bad_seal && length != 0) && fault && length == 0);
        cover($past(done && request_cmd && rst_n) && done && !fault);
    end
end

// Qualification reference counts consecutive samples disagreeing with the
// last accepted level. Occupancy never consults the DUT's history registers.
// These four formal-only probes are connected after flattening. They
// observe real filter state. They impose no assumptions or DUT inputs.
(* keep *) wire [3:0] f_live_held, f_old1, f_old2, f_old3;
genvar filter_lane;
generate for(filter_lane=0; filter_lane<4; filter_lane=filter_lane+1) begin : f_filter
    reg held_bit;
    reg [1:0] streak;
    wire raw_bit = synchronized[filter_lane];
    wire next_held = (raw_bit != held_bit && streak == 3) ? raw_bit : held_bit;
    always @(posedge clk) begin
        if(context_flush) begin
            held_bit <= 0;
            streak <= 0;
        end else if(raw_bit == held_bit || streak == 3) begin
            held_bit <= next_held;
            streak <= 0;
        end else streak <= streak + 2'd1;
        if(history[0]) begin
            assert(held_bit == f_live_held[filter_lane]);
            assert(streak == ((f_old1[filter_lane] == held_bit) ? 0 :
                              (f_old2[filter_lane] == held_bit) ? 1 :
                              (f_old3[filter_lane] == held_bit) ? 2 : 3));
            assert(sampled[filter_lane] == (filter_enable[filter_lane] ? next_held : raw_bit));
            cover(filter_enable[filter_lane] && held_bit != raw_bit && streak == 2 &&
                  sampled[filter_lane] != raw_bit);
            cover(filter_enable[filter_lane] && held_bit != raw_bit && streak == 3 &&
                  sampled[filter_lane] == raw_bit);
        end
    end
end endgenerate
`endif
