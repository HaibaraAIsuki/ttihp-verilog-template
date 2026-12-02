// Bound to the real Tiny Tapeout top and real V6 core. The induction harness
// imposes only an initial sampled assertion of either raw control. There is
// no minimum deassertion pulse width, allowed clock pattern or serial frame.
wire [8:0] f_guard_length;
wire f_guard_append = enabled && !running && !fault && valid && command==2 && !fifo_status[7] && f_guard_length<256;
reg f_global_seen=0;
reg [2:0] f_ghistory=0;
reg [1:0] f_edge_count;
wire f_raw = ena && rst_n;
// Independent saturating count represented numerically rather than a shifted
// one. Raw assertion clears it immediately, without a sampled positive edge.
always @(posedge clk or negedge f_raw) begin
    if(!f_raw) f_edge_count <= 2'd0;
    else if(f_edge_count < 2) f_edge_count <= f_edge_count + 1'b1;
end
reg f_clock_seen=0;
reg f_any_append=0;
reg f_last_disabled;
always @(posedge clk) begin
    f_clock_seen<=1; f_last_disabled<=!enabled;
    if(!enabled) f_any_append<=0;
    else if(f_guard_append) f_any_append<=1;

end
always @($global_clock) begin
    f_global_seen<=1; f_ghistory<={f_ghistory[1:0],1'b1};
    if(!f_global_seen) assume(!f_raw);
    if(f_global_seen) begin
        assert(enabled==(f_edge_count==2));
        assert((release_pipe==0 && f_edge_count==0) ||
               (release_pipe==1 && f_edge_count==1) ||
               (release_pipe==3 && f_edge_count==2));
        if(!f_raw || f_edge_count!=2) assert(uio_oe==0);
        else assert(uio_oe==oe);
        if(!f_raw) assert(!enabled);
        if(f_clock_seen && f_last_disabled) begin
            assert(f_guard_length==0 && !running && !done && !fault && oe==0);
            assert(!receiving && !armed && !valid && count==0);
        end
        if(!f_clock_seen) assert(f_edge_count==0 && !enabled);
        if(f_clock_seen && !f_any_append) begin
            assert(f_guard_length==0 && !running && oe==0);
            assert(uio_oe==0);
        end
        cover(f_raw && f_edge_count==1 && !enabled);
        cover(f_raw && f_edge_count==2 && enabled);
        // A real falling/rising control pair inside a stable sampled clock
        // level, after qualification had already completed.
        if(f_ghistory[2]) begin
            cover(clk==$past(clk) && clk==$past(clk,2) && $past(enabled,2) &&
                  $past(ena,2) && $past(ena) && ena && !$past(rst_n) && rst_n && !enabled);
            cover(clk==$past(clk) && clk==$past(clk,2) && $past(enabled,2) &&
                  $past(rst_n,2) && $past(rst_n) && rst_n && !$past(ena) && ena && !enabled);
            cover(f_clock_seen && !f_any_append && enabled && !running && uio_oe==0);
        end
    end
end
