// SPDX-License-Identifier: Apache-2.0
// Compare an arbitrary word of the accepted raw boot stream with the
// actual RAM, continuing through the first CPU instruction reply.
reg [31:0] image_word;
reg [2:0] age;
reg init_seen=0;
wire take_digit = rst_n && push && loaded=={1'b0,pidx};
always @(posedge clk) begin
    init_seen<=1;
    if(!live) age<=0;
    else if(age<4) age<=age+1;
    if(take_digit) image_word[31-4*nib -: 4]<=raw_ui[3:0];
    if(init_seen) begin
        assert(age<=4);
        assert(loaded<=1024);
        if(!go) assert(age==0);
        if(go) assert(loaded==1024);
        if(push) assert(raw_ui[7:4]==8 && ui[3:0]==raw_ui[3:0]);
        if(loaded=={1'b0,pidx}) begin
            for(integer k=0;k<7;k=k+1) if(nib>k)
                assert(image_word[31-4*k -: 4]==(shift >> (4*(nib-k-1)) & 15));
        end
        if(loaded>{1'b0,pidx} && age<4) assert(image_word==pview);
        if(live && age<4) begin
            assert(!trap[0]);
            if(age<2) assert(!valid[0] && !issue && !ack[0]);
            if(age==2) assert(issue && valid[0] && is_fetch[0] && !be[0] && addr[0]==0);
            if(age==3) begin
                assert(ack[0] && valid[0] && is_fetch[0] && !be[0] && addr[0]==0);
                if(!pidx) assert(result==image_word);
            end
        end
    end
end
