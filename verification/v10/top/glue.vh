// SPDX-License-Identifier: Apache-2.0
// Interface contracts in the actual chip with one PicoRV32 and four engines.
// No assumptions in this observer. Only the outermost first edge is constrained.
reg seen=0;
wire [3:0] exact_commands={a==32'h408c,a==32'h4088,a==32'h4084,a==32'h4080};
wire [3:0] cmd_spec = issue && (&strb) && !quiet && !stream_mode ? exact_commands : 0;
wire bad_access=issue && ((a>=6144 && !(a>=32'h4000 && a<32'h4100)) ||
                 (a==32'h4008 && |strb));
wire f_finish=issue && a==32'h4004 && (&strb);
wire [3:0] safe_to_fire = {state[3][23],state[2][23],state[1][23],state[0][23]}
                           & ~(active[3:0]|fault[3:0]);
wire bank_empty=!live || !leased || stream_mode || quiet || control;
always @(posedge clk) begin
    seen<=1;
    if(!seen) assert(!live && !rst_n);
    if(seen) begin
        // Origin of the assumptions used by the standalone proofs.
        assert(!pick1 && !valid[1] && !trap[1] && !ack[1]);
        assert(!upload || (!issue && !live && !go));
        assert(!issue || (live && !push && !upload && loaded==1024));
        assert(!go || loaded==1024);
        assert(loaded<=1024 && (!loaded[10] || !nib));
        assert(ack=={1'b0,$past(issue)});
        assert(!issue || !$past(issue));
        if(valid[0]) begin
            assert(a[1:0]==0);
            assert(command_hit[0]==((&strb) ? exact_commands : 4'd0));
        end
        assert(addressed==cmd_spec);
        assert(member_ready==safe_to_fire);
        assert(!(addressed & launches));
        assert(!(launches & ~safe_to_fire));
        if(launches!=0)
            assert(live && leased && fire && !quiet && !stream_mode && !deny && d==1);
        if($past(group_error)) assert(rejected[0]);
        if($past(bank_empty)) assert(!mail && !mail_valid && !reader_fresh);
        if($past(!live)) begin
            assert(!active && !done && !fault && !pen && !leased && !quiet && !stream_mode);
            assert(!armed && !finished && !bad && !rate && !use_mac && !polynomial && !residue);
            assert(!deny && !wide && !rejected);
        end
        assert((active & fault)==0 && (done & active)==0 && (fault & done)==0);
        assert(!stream_mode || (leased && parked));
        assert(!transferring || (live && !quiet && leased && !launches && !addressed));
        if($past(live && config_locked))
            assert({rate,use_mac,polynomial,residue}==$past({rate,use_mac,polynomial,residue}));
        if(transferring && $past(transferring))
            assert({rate,use_mac,polynomial,residue}==$past({rate,use_mac,polynomial,residue}));
        if(stream_mode && use_mac && rate[1]) assert(polynomial[31]);
        if(!live || quiet) assert(oe==0);
        if(leased) begin
            assert(remapped_uo==pout[7:0] && dout==pout[15:8] && oe==router_oe);
            if(stream_mode) assert((dout & ~oe)==0);
            if(live && !quiet && !stream_mode && $past(live && leased && !quiet && !stream_mode)) begin
                assert((dout & ~oe)==($past(dout & oe) & ~oe));
            end
        end
        assert(wide[1]==wide[0]);
        if(live && !leased && !quiet) begin
            if(!wide[0]) assert(oe=={4'b0,pen[12],pen[8],pen[4],pen[0]} &&
                               dout=={4'b0,pdata[12],pdata[8],pdata[4],pdata[0]});
            else assert(oe=={pen[7],pen[3],pen[6],pen[2],pen[5],pen[1],pen[4],pen[0]} &&
                       dout=={pdata[7],pdata[3],pdata[6],pdata[2],pdata[5],pdata[1],pdata[4],pdata[0]});
        end
        assert(bad==$past(live && (bad || bad_access)));
        assert(finished=={1'b0,$past(live && (finished[0] || f_finish))});
        if($past(issue && io)) begin
            assert(sel==3 && ack==1);
            case ($past(a))
                32'h4000: assert(result==0);
                32'h4010: assert(result==$past(rejected[0]));
                32'h4014: assert(result==$past(wide[0]));
                32'h4018: assert(result==$past({use_mac,transferring ? (use_mac ? ms : gs) : 8'b0,rate}));
                32'h401c: assert(result==$past({deny,quiet,stream_mode,leased}));
                32'h4020: assert(result==$past(polynomial));
                32'h4024: assert(result==$past(residue));
                32'h4028: assert(result==$past({safe_to_fire,armed}));
                32'h402c: assert(result==$past({mail_valid[1],mail[31:16]}));
            endcase
        end
    end
end
generate for(genvar e=0;e<4;e=e+1) begin : f_cores
   wire [1:0] who=selector[2*e+:2];
   wire [15:0] val=mail[16*e+:16];
   // Reader history is independent of the DUT's unread register. Mark
   // consumption by slot and forget it on overwrite or invalidation.
   reg [3:0] consumed;
   always @(posedge clk) begin
       if(bank_empty || clear_mail[e]) consumed<=0;
       else consumed<=(consumed | (snapshot[e] ? (4'b1 << who) : 0)) &
                       ~publish & ~clear_mail;
   end
   always @(posedge clk) if(seen) begin
       assert(!(|pen[4*e+:4]) || active[e]);
       if(launches[e]) assert(live && !fault[e] && !active[e] && !addressed[e] && state[e][23]);
       if($past(launches[e])) assert(active[e] && !fault[e] && !done[e] && !mail_valid[e]);
       if($past(fault[e] || clear_mail[e])) assert(!mail_valid[e] && !val);
       assert(!fault[e] || clear_mail[e]);
       if(!mail_valid[e]) assert(val==0);
       if(!fault[e] && !$past(bank_empty || clear_mail[e])) begin
           if($past(publish[e]))
               assert(mail_valid[e] && val==$past(pub_data[16*e+:16]));
           else
               assert(val==$past(val) && mail_valid[e]==$past(mail_valid[e]));
       end
       assert(reader_data[16*e+:16]==mail[16*who+:16]);
       assert((f_unread[4*e+:4] & ~fault[3:0])==(mail_valid & ~consumed));
       assert(reader_fresh[e]==(mail_valid[who] && !consumed[who]));
       if(fault[e]) assert(!mail_valid[e] && !val);
       if(fault[{1'b0,who}]) assert(!reader_valid[e] && !reader_fresh[e] && !reader_data[16*e+:16]);
       if($past(snapshot[e] && fault[{1'b0,who}])) assert(!pub_data[16*e+:16]);
       assert(reader_valid[e]==mail_valid[who] && (!reader_fresh[e] || reader_valid[e]));
       if($past(snapshot[e])) assert(pub_data[16*e+:16]==$past(reader_data[16*e+:16]));
       if($past(issue && a==32'h4030+4*e)) assert(result==$past({mail_valid[e],val}));
       if($past(issue && a==32'h4040+4*e)) assert(result==$past(state[e]));
   end
end endgenerate
// SPDX-License-Identifier: Apache-2.0
// Supplement for the single-controller B601. Recompute transaction events
// from CPU request pins. Reuse the sampled device state, no new assumptions.
wire g_accept = live && valid[0] && !ack[0];
wire [31:0] g_addr=addr[0], g_data=wd[0];
wire g_word = g_accept && be[0]==15;
wire g_route=g_word && g_addr>=32'h40c0 && g_addr<32'h4100;
wire g_control=g_word && g_addr==32'h401c;
wire g_unlocked=!leased && !quiet && !(|active) && !(|pen);
wire g_wide=g_word && g_addr==32'h4014;
wire g_rate=g_word && g_addr==32'h4018;
wire g_poly=g_word && g_addr==32'h4020;
wire g_res=g_word && g_addr==32'h4024;
wire g_rate_ok=(g_data<=5 || ((g_data==6 || g_data==7) && polynomial[31]));
wire g_arm=g_word && g_addr==32'h4028;
wire g_fire=g_word && g_addr==32'h402c;
wire g_avail=live && leased && !quiet && !stream_mode && !deny;
wire g_arm_ok=g_avail && (g_data>=1 && g_data<=15) && ((g_data[3:0] & safe_to_fire)==g_data[3:0]);
wire g_fire_ok=g_avail && g_data==1 && armed!=0 && (armed & safe_to_fire)==armed;
wire g_drop=!g_avail || g_control || g_route || (|(armed & cmd_spec)) || g_fire;
wire [3:0] g_arm_next=g_drop ? 0 : g_arm ? (g_arm_ok ? g_data[3:0] : 4'h0) : armed;
wire g_group_err=(g_arm && !g_arm_ok) || (g_fire && !g_fire_ok);
wire g_bad_lane=g_accept && ((g_addr>=32'h4050 && g_addr<32'h4060) ||
                              (g_addr>=32'h4090 && g_addr<32'h40a0));
wire g_bad_cmd=g_word && g_addr>=32'h4080 && g_addr<32'h4090 && (stream_mode || quiet);
wire g_bad_cfg=(g_rate && (!g_unlocked || !g_rate_ok)) || ((g_poly || g_res) && !g_unlocked);
wire g_clear=g_word && g_addr==32'h4010;
wire g_reject=g_group_err || g_bad_lane || g_bad_cmd || g_bad_cfg ||
              (g_wide && (leased || quiet || (|active))) || (rejected[0] && !g_clear);
always @(posedge clk) if(seen) begin
    // The original register mirrors must agree with the requested mode.
    if($past(live)) begin
        if($past(g_wide && !leased && !quiet && !(|active)))
            assert(wide=={2{$past(g_data[0])}});
        else assert(wide==$past(wide));
        assert(rejected[0]==$past(g_reject));
        assert({use_mac,rate}==$past(g_rate && g_rate_ok && g_unlocked ? g_data[2:0] : {use_mac,rate}));
        assert(polynomial==$past(g_poly && g_unlocked ? g_data : polynomial));
        assert(residue==$past(g_res && g_unlocked ? g_data : residue));
    end
    assert(config_map==g_route && control==g_control);
    assert(arm==g_arm && fire==g_fire);
    assert(launches==(g_fire && g_fire_ok ? armed : 4'h0));
    assert(group_error==g_group_err);
    assert(armed==$past(g_arm_next));
    // Characterize the release's undocumented behavior on unmapped reads.
    // Concrete example at 0x1840, outside both RAM windows and the MMIO page.
    if($past(g_accept && be[0]==0 && g_addr==32'h1840)) begin
        assert(bad && ack[0]);
        assert(result==$past(state[0]));
    end
end
