// SPDX-License-Identifier: Apache-2.0
// FIFO refinement, included by the production ppe_engine FORMAL hook.
// Canonical lists are in oldest-first order. They have no circular pointers.
// q_due is observations remaining on a finite stalled queue instruction.
reg q_seen = 0;
reg [1:0] q_tn, q_rn;
reg [7:0] q_t0, q_t1, q_r0, q_r1;
reg [10:0] q_due;
wire q_window = cmd_valid && cmd==10 && !running && !fault &&
    arg[7:0] <= arg[15:8] && arg[15:8] < length &&
    (!(ENHANCED && profile) || arg[15:8]<128);
wire q_reset = !rst_n || (cmd_valid && (cmd==1 || (cmd==11 && arg==0))) || q_window;
wire q_push = rst_n && cmd_valid && cmd==8 && arg<256 && !fault && q_tn<2;
wire q_pop = rst_n && cmd_valid && cmd==9 && arg==0 && q_rn>0;
wire q_host_ok = !cmd_valid || cmd==0 || cmd==7 || (cmd==12 && arg==0) || q_push || q_pop;
wire q_slot = running && pc<length && pc>=base && pc<=last && !returning && insn[15:12]==15;
wire q_issue = rst_n && !fault && !guard_hit && q_host_ok && q_slot;
wire q_get = q_issue && !insn[11] && q_tn>0;
wire q_put = q_issue && insn[11] && q_rn<2;
wire q_stall = q_issue && !q_get && !q_put;
wire q_inf = insn[10:0]==2047;
wire [10:0] q_left = q_due!=0 ? q_due : insn[10:0]+11'd1;
wire q_timeout = q_stall && !q_inf && q_left==1;
wire q_hold = q_stall && !q_timeout;

always @(posedge clk) begin
    if(!q_seen) assume(!rst_n);
    q_seen<=1;
    // The group controller starts an idle engine without a concurrent command.
    if(group_start) assume(!running && !cmd_valid);
`ifdef FIFO_REACH
    assume(!group_start);
`endif
    if(q_reset) begin
        q_tn<=0;
        q_rn<=0;
    end else begin
        q_tn <= q_tn - q_get + q_push;
        q_rn <= q_rn - q_pop + q_put;
        if(q_get) q_t0<=q_t1;
        if(q_pop) q_r0<=q_r1;
        if(q_push) begin
            if(q_tn==0 || q_get) q_t0<=arg[7:0];
            else q_t1<=arg[7:0];
        end
        if(q_put) begin
            if(q_rn==0 || q_pop) q_r0<=rx;
            else q_r1<=rx;
        end
    end
    if(q_hold && !q_inf) q_due<=q_left-1'b1;
    else q_due<=0;

    if(q_seen) begin
        assert(!(running && fault));
        assert(q_tn<=2 && q_rn<=2);
        assert(tx_count==q_tn && rx_count==q_rn);
        assert(fifo_status[5:0]=={q_tn,q_rn,!fault && q_tn<2,q_rn>0});
        assert(fifo_head==(q_rn==0 ? 8'h00 : q_r0));
        if(q_tn!=0) assert(tx_head==q_t0);
        if(q_tn==2) assert((tx_rd ? tx_a : tx_b)==q_t1);
        if(q_rn==2) assert((rx_rd ? rx_a : rx_b)==q_r1);
        assert(tx_push==q_push && rx_pop==q_pop);
        assert(tx_get==q_get && rx_put==q_put && execute_queue==q_issue);
        // A read can overlap RXPUT. It never consumes an entry.
        if(cmd_valid && (cmd==7 || cmd==0)) assert(!rx_pop && !tx_push);
        if(q_due!=0) assert(q_slot && !q_inf && elapsed!=0 && !fault);
        if(q_slot) begin
            if(q_due==0) assert(elapsed==0);
            else assert({1'b0,elapsed}+q_due=={2'b0,insn[10:0]}+13'd1);
        end
        if($past(q_get || q_put)) begin
            assert(running && !fault && elapsed==0 && pc==$past(pc)+9'd1);
            assert(rx==$past(rx));
            assert(tx==($past(q_get) ? $past(q_t0) : $past(tx)));
        end
        if($past(q_timeout))
            assert(fault && !running && !done && pin_oe==0);
        if($past(q_hold)) begin
            assert(running && !fault && pc==$past(pc) && insn==$past(insn));
            assert({rx,tx}==$past({rx,tx}));
            if($past(q_inf)) assert(elapsed==0);
        end
        cover(q_get && q_push && q_t0!=arg[7:0]);
        cover(q_put && q_pop && q_r0!=rx);
        cover(q_get && q_tn==2 && q_t0!=q_t1);
        cover(q_pop && q_rn==2 && q_r0!=q_r1);
        cover(q_get && q_due==1);
        cover(q_put && q_due==1);
        cover(q_push && q_timeout && !insn[11]);
        cover(q_pop && q_timeout && insn[11]);
        cover(q_get && q_inf && $past(q_hold && q_push));
        cover(q_put && q_inf && $past(q_hold && q_pop));
        cover(q_put && cmd_valid && cmd==7 && q_rn==1);
        cover(q_window && q_tn!=0 && q_rn!=0);
    end
end
