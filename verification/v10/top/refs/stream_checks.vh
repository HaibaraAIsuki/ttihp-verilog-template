// SPDX-License-Identifier: Apache-2.0
// Observer only. All reference transactions are computed from public inputs
// and two in-order shift queues. No DUT state or output drives these queues.
reg f_seen=0;
reg [15:0] f_tx, f_rx;
reg [2:0] f_tn, f_rn;
reg [1:0] f_bit, f_pos;
reg [3:0] f_partial;
reg [4:0] f_left;
reg f_short, f_odd;
reg f_ever, f_under, f_loss;
reg f_prev_h_stall, f_prev_p_stall;
reg [3:0] f_prev_h_data;
reg [1:0] f_prev_p_data;
wire f_slot = mode==0 ? f_left==1 : mode==1 ? f_odd : 1'b1;
wire f_pair = mode==3;
wire [2:0] f_width = f_pair ? 2 : 1;
wire f_host_ready = f_tn<4;
wire f_host_valid = f_rn>0;
wire f_peer_valid = f_slot && f_tn>0;
wire f_peer_ready = f_slot && f_rn<4;
wire f_push = ui[4] && f_host_ready;
wire f_drain = ui[5] && f_host_valid;
wire f_emit = pads[7] && f_peer_valid;
wire f_accept = pads[6] && f_peer_ready;
wire f_sent = f_emit && ({1'b0,f_bit}+f_width==4);
wire f_built = f_accept && ({1'b0,f_pos}+f_width==4);
wire [1:0] f_input = f_pair ? pads[5:4] : {1'b0,pads[4]};
wire [3:0] f_in_word = f_partial | ({2'b0,f_input} << f_pos);
wire [1:0] f_output = !f_peer_valid ? 2'b00 :
                 f_pair ? (f_bit==0 ? f_tx[1:0] : f_tx[3:2]) : {1'b0,f_tx[f_bit]};
wire f_lost_h = f_prev_h_stall && (!ui[4] || ui[3:0]!=f_prev_h_data);
wire f_lost_p = f_prev_p_stall && (!pads[6] || f_input!=f_prev_p_data);

function automatic [15:0] f_fifo;
    input [15:0] q;
    input [2:0] size;
    input remove_head, append_tail;
    input [3:0] word;
    reg [19:0] t;
    begin
        t = {4'b0,q};
        if (append_tail) t[4*size+:4] = word;
        f_fifo = remove_head ? t[19:4] : t[15:0];
    end
endfunction

always @(posedge clk) begin
    f_seen <= 1;
    if(!f_seen) assume(!rst_n);
    // owned.v allows a rate change only outside an active lease.
    if(f_seen && rst_n && $past(rst_n)) assume(mode==$past(mode));
    if(!rst_n) begin
        f_tn<=0; f_rn<=0; f_tx<=0; f_rx<=0;
        f_bit<=0; f_pos<=0; f_partial<=0;
        f_left<=13; f_short<=0; f_odd<=0;
        f_ever<=0; f_under<=0; f_loss<=0;
        f_prev_h_stall<=0; f_prev_p_stall<=0;
    end else begin
        if(f_left==1) begin
            f_left <= f_short ? 13 : 12;
            f_short <= !f_short;
        end else f_left <= f_left-1;
        f_odd <= !f_odd;
        f_tx <= f_fifo(f_tx, f_tn, f_sent, f_push, ui[3:0]);
        f_rx <= f_fifo(f_rx, f_rn, f_drain, f_built, f_in_word);
        f_tn <= f_tn-f_sent+f_push;
        f_rn <= f_rn-f_drain+f_built;
        if (f_emit) f_bit <= f_bit+f_width;
        if (f_accept) begin
            f_pos <= f_pos+f_width;
            f_partial <= f_built ? 0 : f_in_word;
        end
        if(f_emit) f_ever<=1;
        if(f_ever && f_slot && pads[7] && !f_peer_valid) f_under<=1;
        if(f_lost_h || f_lost_p) f_loss<=1;
        f_prev_h_stall <= ui[4] && !f_host_ready;
        f_prev_p_stall <= pads[6] && !f_peer_ready;
        f_prev_h_data <= ui[3:0];
        f_prev_p_data <= f_input;
    end

    if(f_seen && rst_n) begin
        // Interface contract
        assert(oe==8'h0f);
        assert(dout=={4'b0,f_peer_ready,f_peer_valid,f_output});
        assert(uo=={f_under,f_loss,f_host_valid,f_host_ready,
                    (f_host_valid ? f_rx[3:0] : 4'b0)});
        // Relations below are proved as joint invariants, never assumed.
        assert(step==f_slot);
        if(mode==0) begin
            assert(f_left>=1 && f_left<=(f_short ? 12 : 13));
            assert(phase==(f_short ? 25 : 13)-f_left);
        end
        if(mode==1) assert(f_odd==phase[0]);
        assert(f_tn<=4 && f_rn<=4 && f_tn==tn && f_rn==rn);
        assert(tw==tr+f_tn[1:0] && rw==rr+f_rn[1:0]);
        assert(ti==f_bit && ri==f_pos);
        if(f_tn==0) assert(f_bit==0);
        if(f_rn==4) assert(f_pos==0);
        if(f_pair) assert(!f_pos[0] && !f_bit[0]);
        case(f_pos)
            0: assert(f_partial==0);
            1: assert(f_partial=={3'b0,packed_rx[3]});
            2: assert(f_partial=={2'b0,packed_rx[3:2]});
            3: assert(f_partial=={1'b0,packed_rx[3:1]});
        endcase
        assert(started==f_ever && hold_h==f_prev_h_stall && hold_r==f_prev_p_stall);
        if(hold_h) assert(prior_h==f_prev_h_data);
        if(hold_r) assert(prior_r==f_prev_p_data);
    end
end

genvar fi;
generate for(fi=0;fi<4;fi=fi+1) begin: f_qrel
    wire [1:0] t_index=tr+fi;
    wire [1:0] r_index=rr+fi;
    always @(posedge clk) if(f_seen && rst_n) begin
        if(fi<f_tn) assert(tx[t_index]==f_tx[4*fi+:4]);
        if(fi<f_rn) assert(rx[r_index]==f_rx[4*fi+:4]);
    end
end endgenerate

// Cover witnesses supplement the inductive checks. A legal blocked producer
// keeps valid and its data unchanged until the next acceptance.
reg f_reset_pending=0;
reg [1:0] f_old_mode;
always @(posedge clk) begin
    f_reset_pending<=f_seen && !rst_n && $past(rst_n) && f_bit!=0 && f_pos!=0;
    f_old_mode<=$past(mode);
end
always @(posedge clk) if(f_seen && rst_n) begin
    cover(mode==0 && f_sent && f_built && !f_loss);
    cover(mode==1 && f_sent && f_built && !f_loss);
    cover(mode==2 && f_sent && f_built && !f_loss);
    cover(mode==3 && f_sent && f_built && !f_loss);
    cover(f_tn==4 && f_rn==4 && !f_loss);
    cover(f_prev_h_stall && f_prev_p_stall && f_push && f_accept &&
          !f_lost_h && !f_lost_p && !f_loss);
    cover(f_sent && f_push && f_built && f_drain && tw==3 && rw==3 && !f_loss);
    cover(f_loss && f_under);
    cover(f_reset_pending && mode!=f_old_mode && !f_tn && !f_rn &&
          !f_under && !f_loss && !f_bit && !f_pos);
    cover(mode==0 && f_prev_p_stall && f_accept && !f_lost_p && !f_loss);
    cover(mode==1 && f_prev_p_stall && f_accept && !f_lost_p && !f_loss);
    cover(mode==2 && f_prev_p_stall && f_accept && !f_lost_p && !f_loss);
    cover(mode==3 && f_prev_p_stall && f_accept && !f_lost_p && !f_loss);
end
