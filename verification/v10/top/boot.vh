// SPDX-License-Identifier: Apache-2.0
// Independent serial parser. State denotes the state prior to the sampled edge.
// ref_count counts nibbles of image data only. Trailer is checked against the
// four stored checksum nibbles, independently of the implementation's residue test.
reg f_seen=0, f_wait=0;
reg [1:0] f_age;
always @(posedge clk or negedge selected)
    if(!selected) f_age<=0;
    else if(f_age!=2) f_age<=f_age+1;
wire f_ready=selected && f_age==2;
wire f_reset=!f_ready || f_wait;
reg [13:0] f_count;
reg [2:0] f_digit;
reg f_go, f_bad, f_mismatch;
reg [15:0] f_crc;
reg [31:0] f_pack;
function automatic [15:0] ref4(input [15:0] c,input [3:0] nibble_in);
    reg [3:0] mix;
    begin
       // MSB-first x^16 + x^12 + x^5 + 1, four feedbacks in parallel.
       mix=c[15:12]^nibble_in;
       ref4={c[11:0],4'b0}^{mix,3'b0,mix,1'b0,mix};
    end
endfunction
wire f_full=f_count==8192;
wire f_verified=f_digit==4 && !f_bad;
wire f_receiving=!f_reset && !f_go && !f_bad;
wire f_data=f_receiving && !f_full && ui_in[7:4]==8;
wire f_check=f_receiving && f_full && f_digit<4 && ui_in[7:4]==9;
wire f_launch=f_receiving && f_full && f_verified && ui_in==8'h40;
wire f_wrong=ui_in[3:0]!=f_crc[15:12];
wire [31:0] f_next_pack=(f_pack<<4)|{28'd0,ui_in[3:0]};
always @(posedge clk) begin
    f_seen<=1;
    if(!f_seen) assume(!selected);
    f_wait<=f_ready && !f_go && ui_in==8'h20;
    if(f_reset) begin
        f_count<=0; f_digit<=0; f_go<=0; f_bad<=0;
        f_mismatch<=0; f_crc<=16'hffff; f_pack<=0;
    end else if(f_data) begin
        f_count<=f_count+1; f_crc<=ref4(f_crc,ui_in[3:0]);
        f_pack<=f_next_pack;
    end else if(f_check) begin
        f_digit<=f_digit+1;
        f_mismatch<=f_mismatch || f_wrong;
        if(f_digit==3) f_bad<=f_mismatch || f_wrong;
        f_crc<=f_crc<<4;
    end else if(f_launch) f_go<=1;
    else if(f_receiving && ui_in!=0) f_bad<=1;
    if(f_seen) begin
        assert(f_age<=2);
        assert(release_pipe[1]==(f_age==2));
        assert(release_pipe[0]==(f_age!=0));
        assert(restart==f_wait && core_reset_n==!f_reset);
        assert(f_count<=8192 && f_digit<=4);
        assert(!f_digit || f_full);
        assert(!f_go || (f_full && f_verified && !f_mismatch));
        if(f_verified) assert(!f_mismatch && crc==0);
        assert((f_crc & ~(16'hffff << (4*f_digit)))==0);
        assert(!f_wait || !f_go);
        assert(f_bad==rejected && f_verified==verified);
        assert(f_go==running && f_full==full);
        assert(f_count=={f_words,f_nib});
        assert(f_pack==f_shift);
        assert(f_push==f_data);
        assert(f_upload==(f_data && f_count[2:0]==7));
        if(f_upload) assert(f_write_addr==f_count[12:3] && f_write_data==f_next_pack);
        assert(data_valid==f_data && crc_valid==f_check && start==f_launch);
        assert(trailer==f_digit[1:0]);
        if(!f_digit) assert(!f_mismatch && !f_error);
        if(!f_reset && !f_go)
            assert(uo_out=={1'b0,f_full,f_bad,f_verified,3'b000,1'b1});
        if(f_reset) assert(!uo_out);
        if(!f_go || f_reset) assert(!uio_oe && !uio_out);
        if(f_go && !f_reset) begin
            assert(uio_oe==direction && uio_out==drive);
            assert(uo_out==(leased ? remapped_uo : status));
        end
        if(f_go && !$past(f_go)) assert($past(f_launch));
        if($past(f_reset)) assert(!running && !full && !verified && !rejected && crc==16'hffff);
        if(!f_full || f_digit==0) assert(f_crc==crc);
        if(!f_bad && f_full) begin
            // The zero-residue decoder and a direct prefix comparison must agree.
            assert(f_delta==(crc^f_crc));
            assert(f_mismatch==(|f_error));
            assert((f_error & (16'hffff << (4*f_digit)))==0);
        end
    end
end
reg [15:0] f_error;
always @(posedge clk) begin
    if(f_reset) f_error<=0;
    else if(f_check) f_error<={f_error[11:0],f_crc[15:12]^ui_in[3:0]};
end
// Residue delta is the degree-16 reduction of the input mismatch times x^16.
wire [15:0] f_delta=ref4(ref4(ref4(ref4(0,f_error[15:12]),f_error[11:8]),f_error[7:4]),f_error[3:0]);
always @* if(!selected) assert(!uo_out && !uio_oe && !uio_out);
// Progress in accepted serial symbols. The host may pause indefinitely.
wire [13:0] f_remaining = 14'd8197 - f_count - f_digit - f_go;
always @(posedge clk) if (f_seen) begin
    if(f_go) assert(f_remaining==0);
    if($past(f_reset)) assert(f_remaining==8197);
    if($past(f_data || f_check || f_launch)) assert(f_remaining+1==$past(f_remaining));
    if($past(f_receiving && ui_in==0)) assert(f_remaining==$past(f_remaining));
    if(f_remaining==1 && !f_bad && !f_reset && ui_in==8'h40) assert(f_launch);
end
