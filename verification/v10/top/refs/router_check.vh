// SPDX-License-Identifier: Apache-2.0
// Observe the selected path through the existing FULL=1 router.
// No assumptions on host commands, blocked, data, selectors or logical sources.
(* anyconst *) reg [3:0] f_slot;
reg f_seen=0;
wire f_word_ok = data < 1024 && (slot>=8 || !data[9]);
wire f_cfg = live && !guard && !blocked;
wire f_put = f_cfg && write_map && !control && !enabled && f_word_ok && !written[slot];
wire f_park = f_cfg && !write_map && control && data==0;
wire f_acq = f_cfg && !write_map && control && (data==1 || data==2) &&
             !enabled && !rejected && written==16'hffff;
wire f_deny = (write_map || control) && !(f_put || f_park || f_acq);
always @(posedge clk) begin
    if(!f_seen) assume(!live);
    f_seen<=1;
    if(f_seen) begin
        assert(!stream || enabled);
        assert(!enabled || written==16'hffff);
        assert((mask & ~written)==0 && (od & ~written)==0 && !od[7:0]);
        assert(enabled==( $past(live && !f_park && (enabled || f_acq)) ));
        assert(stream==$past(live && !f_park && (stream || (f_acq && data==2))));
        assert(guard==$past(f_park || f_acq));
        assert(rejected==$past(live && !f_park && (rejected || f_deny)));
        if($past(!live || f_park)) assert(written==0 && mask==0 && od==0);
        else if($past(f_put && slot==f_slot)) begin
            assert(written[f_slot]);
            assert({od[f_slot],mask[f_slot],outs[f_slot],ins[f_slot]}==$past(data[9:0]));
        end else begin
            assert({written[f_slot],od[f_slot],mask[f_slot],outs[f_slot],ins[f_slot]}==
                   $past({written[f_slot],od[f_slot],mask[f_slot],outs[f_slot],ins[f_slot]}));
        end
        assert(logical_in[f_slot]==(!enabled || physical_in[ins[f_slot]]));
        if(stream) assert((physical_out[15:8] & ~pad_oe)==0);
        if(!live || guard || !enabled) assert(!pad_oe && !physical_out);
    end
end
wire f_on=live && enabled && !guard;
wire f_selected=f_on && mask[f_slot] && logical_oe[outs[f_slot]];
wire f_bit=logical_out[outs[f_slot]];
reg f_neg=0;
always @(negedge clk) begin
    f_neg<=1;
    if(f_neg) begin
        assert(mapped[f_slot]==$past((f_selected && f_bit && !od[f_slot]) ||
           (f_on && !stream && f_slot[3] && !od[f_slot] && !f_selected &&
            gate[f_slot[2:0]] && mapped[f_slot])));
        if(f_slot[3]) assert(gate[f_slot[2:0]]==$past(f_selected && (!f_bit || !od[f_slot])));
    end
end
