// SPDX-License-Identifier: Apache-2.0
// Companion to the separate TX cursor proof. It checks the payload and
// zero-pad checksum rules and every output dibit during the FCS interval.
// Phase, queue head, classification and retirement timing are proved by
// the cursor proof. This observer sees no tx_crc in its transition logic.
reg [31:0] t_check;
wire [31:0] t_fcs=~mirror(t_check);
wire t_edge=dout[2] && upper && (mode[0] || tx_phase==9);
wire [3:0] t_word=state==PAD ? 0 : tx[tr][3:0];
always @(posedge clk) begin
    if(!rst_n || state==PRE) t_check<=32'hffffffff;
    else if(t_edge && mode[1]) begin
        if(state==FCS) t_check<=t_check<<4;
        else t_check<=advance_normal(t_check,mirror(polynomial),t_word);
    end
    if(r_seen && rst_n && mode[1]) begin
        assert(gap_active==(idle!=0));
        if(state!=PRE) assert(!gap_active && idle==0);
        if(state!=PRE) assert(t_check==mirror(tx_crc));
        if(state==FCS) begin
            assert(dout[1:0]==(upper ? t_fcs[3:2] : t_fcs[1:0]));
            assert(dout[2]);
        end
    end
end
