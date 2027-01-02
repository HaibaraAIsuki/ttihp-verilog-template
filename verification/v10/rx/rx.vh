// SPDX-License-Identifier: Apache-2.0
// A port-driven receiver. The cycle counter counts elapsed edges from
// recognition of carrier plus 01, and wraps once per complete nibble.
reg r_seen=0;
reg r_busy, r_er, r_loss, r_sticky;
reg [4:0] r_clock;
reg [1:0] r_lo;
reg [4:0] r_prefix;
reg r_bad_prefix;
reg [11:0] r_words;
reg [31:0] r_check;
reg [19:0] r_queue;
reg [2:0] r_size;
wire [4:0] r_half=mode[0] ? 1 : 10;
wire [4:0] r_span=r_half<<1;
wire r_begin=!r_busy && pads[6:4]==3'b101;
wire r_upper=r_busy && r_clock==r_half;
wire r_data=r_upper && pads[6];
wire r_stop=r_upper && !pads[6];
wire [3:0] r_symbol={pads[5:4],r_lo};
// Body length is counted in actual received nibbles after delimiter.
// Saturation one beyond the maximum is sufficient for the length test.
wire r_form_error=mode[1] && (r_bad_prefix || r_prefix!=16 ||
                             r_words<128 || r_words>3036 || r_words[0]);
wire r_bad_check=mode[1] && r_check!=mirror(residue);
wire [3:0] r_status={r_form_error,r_bad_check,r_loss,r_er || pads[7]};
wire r_remove=ui[5] && r_size!=0;
wire [2:0] r_free=4-r_size+r_remove;
wire r_overflow=r_data && r_free<2;
wire r_lost_marker=r_stop && r_free==0;
wire r_insert=(r_data && r_free>=2 && !r_loss) || (r_stop && r_free>0);
wire [4:0] r_item=r_stop ? {1'b1,r_status} : {1'b0,r_symbol};
wire [4:0] r_head=r_size==0 ? 5'd0 : r_queue[4:0];
reg [19:0] r_next;
always @* begin
    r_next=r_remove ? r_queue>>5 : r_queue;
    if(r_insert) r_next[(4-r_free)*5+:5]=r_item;
end
always @(posedge clk) begin
    r_seen<=1;
    if(!r_seen) assume(!rst_n);
    if(r_seen && rst_n && $past(rst_n)) assume(mode==$past(mode));
    if(!rst_n) begin
        r_clock<=0; r_busy<=0; r_size<=0; r_queue<=0; r_sticky<=0;
        r_words<=0; r_prefix<=0; r_bad_prefix<=0;
        r_er<=0; r_loss<=0; r_check<=32'hffffffff;
    end else begin
        r_queue<=r_next;
        r_size<=r_size-r_remove+r_insert;
        if((pads[7] && (r_begin || r_busy)) || r_overflow ||
           r_lost_marker || (r_stop && r_status!=0)) r_sticky<=1;
        if(r_begin) begin
            r_busy<=1; r_clock<=1; r_lo<=1;
            r_words<=0; r_prefix<=0; r_bad_prefix<=0;
            r_er<=pads[7]; r_loss<=0; r_check<=32'hffffffff;
        end else if(r_busy) begin
            if(r_stop) begin r_busy<=0; r_clock<=0; end
            else r_clock<=r_clock==r_span-1 ? 0 : r_clock+1;
            if(r_clock==0) r_lo<=pads[5:4];
            if(pads[7]) r_er<=1;
            if(r_overflow) r_loss<=1;
            if(r_data && mode[1]) begin
                if(r_prefix<16) begin
                    if(r_prefix>=8 && r_symbol==4'hd) r_prefix<=16;
                    else begin
                        r_prefix<=r_prefix+1;
                        if(r_symbol!=5 || r_prefix==15) r_bad_prefix<=1;
                    end
                end else begin
                    if(r_words<3037) r_words<=r_words+1;
                    r_check<=advance_normal(r_check,mirror(polynomial),r_symbol);
                end
            end
        end
    end
    if(r_seen && rst_n) begin
        // Top-level RX ports before routing. Absent data reads as zero.
        assert({dout[3],uo[3:0]}==r_head);
        assert(uo[5]==(r_size!=0) && uo[6]==r_sticky);
        assert(oe==8'h0f);
        // Proved strengthening relations, never environment assumptions.
        assert(r_size<=4 && r_size==rn && rw==rr+r_size[1:0]);
        assert(r_busy==receiving && r_clock<r_span);
        if(r_busy) begin
            assert(second==(r_clock>0 && r_clock<=r_half));
            if(second) assert(r_lo==low);
            if(r_clock==0 || r_clock==r_half) assert(rx_phase==0);
            else if(r_clock<r_half) assert(rx_phase==r_half-r_clock);
            else assert(rx_phase==r_span-r_clock);
            assert(r_er==bad && r_loss==dropping);
            if(mode[1]) begin
                assert(r_prefix<=16 && r_words<=3037);
                assert(r_bad_prefix==header_error);
                assert(r_check==mirror(rx_crc));
                if(r_prefix<16) assert(length==r_prefix && r_words==0);
                else if(r_words<=3036) assert(length==r_words+16);
                else assert(length>3052);
            end
        end
        if(r_data || r_stop) assert(store==r_insert);
        if(r_stop) assert(token==r_status);
        cover(mode==0 && r_data && r_insert);
        cover(mode==1 && r_stop && r_status==0 && r_size!=0);
        cover(mode==2 && r_stop && pads[7] && r_insert);
        cover(mode==3 && r_data && r_prefix==8 && r_symbol==13 && !r_bad_prefix);
        cover(mode==3 && r_data && r_prefix==15 && r_symbol==13 && !r_bad_prefix);
        cover(mode==3 && r_stop && r_prefix==16 && r_bad_prefix);
        cover(r_stop && r_size==4 && r_insert && r_remove);
        cover(r_lost_marker);
        cover(r_overflow && !r_loss);
        cover(r_data && r_loss && r_free>=2 && !r_insert);
        cover(r_size==3 && r_data && r_insert && r_remove);
        cover(r_stop && !mode[1] && r_status==2 && r_insert);
    end
end
genvar ri;
generate for(ri=0;ri<4;ri=ri+1) begin: r_slots
    wire [1:0] rind=rr+ri;
    always @(posedge clk) if(r_seen && rst_n && ri<r_size)
        assert(rx[rind]==r_queue[5*ri+:5]);
end endgenerate
