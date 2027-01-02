// SPDX-License-Identifier: Apache-2.0
// Included only by the existing FORMAL hook in the release ppe_engine.
// A synchronous reset is sampled once. Commands, pins, inboxes, resets and
// memory start unconstrained. The group interface has a separate producer proof.
reg f_seen=0;
reg f_have;
reg [7:0] f_address;
wire f_issue = rst_n && running && !fault && !host_action;
wire f_op = f_issue && in_exec && !guard_hit && !returning;
wire f_select = rst_n && !running && !fault && cmd_valid && cmd==4'he;
wire f_ok = ENHANCED && arg==16'hb601 && sealed && length==256 && last<128 && base<128;
wire f_seal = rst_n && !running && !fault && cmd_valid && cmd==4'hd;
wire f_bad_seal = f_seal && (length==0 || arg!=upload_crc);
wire f_begin = rst_n && !running && !fault &&
               (group_start || (cmd_valid && cmd==5 && length!=0 && arg==length));
wire f_bad_pc = f_issue && !in_exec;
wire f_guard = f_issue && guard_hit && in_exec;
wire f_table = f_op && isolated && (insn==16'ha580 || insn==16'ha5c0);
wire f_return = f_issue && returning && in_exec && !guard_hit;
wire f_arm = f_op && isolated && op==4'hd && insn[8] && !bad_target;
wire f_queue = f_op && op==4'hf;
wire f_bad_branch = f_op && bad_target && (op==7 || op==9 || op==11 || op==13);
// Independent shadow of the programmed window. Before a successful
// WINDOW, ordinary execution is constrained by the current upload length.
// Neither APPEND after WINDOW nor PARK may expand that window.
reg f_window;
reg [7:0] f_base,f_last;
wire f_window_cmd = cmd_valid && cmd==10 && !running && !fault &&
                    (!isolated || !arg[15]) && arg[7:0]<=arg[15:8] &&
                    arg[15:8]<length;
always @(posedge clk) begin
    if(!rst_n || (cmd_valid && cmd==1) || f_bad_seal) begin
        f_base<=0; f_last<=255; f_window<=0;
    end else if(f_window_cmd) begin
        f_base<=arg[7:0]; f_last<=arg[15:8]; f_window<=1;
    end
    if(f_seen) begin
        assert(selecting==f_window_cmd);
        assert(base==f_base && f_window==fixed_window);
        if(f_window) assert(f_base<=f_last && f_last<length && last==f_last);
        else assert(!f_base && f_last==255 && last==(length[7:0]-8'd1));
        if(running) begin
            assert(in_exec==(pc>=f_base && pc<=f_last && pc<length));
            assert(bad_target==(insn[7:0]<f_base || insn[7:0]>f_last ||
                                 insn[7:0]>=length));
        end
    end
end
wire f_stopped = !rst_n || clearing || parking || selecting;
always @(posedge clk) begin
    f_seen <= 1;
    if(!f_seen) assume(!rst_n);
    if(group_start) assume(rst_n && sealed && !running && !fault && !cmd_valid);
    if(!rst_n || clearing || append_ok) f_have<=0;
    else if(memory_enable) begin f_have<=1; f_address<=memory_addr; end
    if(f_seen) begin
        // Every nonzero timer belongs to a held instruction. This is a
        // proved invariant, never an input assumption or a shorter budget.
        if (running && elapsed!=0) begin
            assert(in_exec && !returning);
            assert((op==1 && elapsed<=imm) ||
                   (op==3 && elapsed<=wait_limit) ||
                   (op==15 && imm[10:0]!=2047 && elapsed<=imm[10:0]));
        end
        assert(length<=256 && base<=last);
        assert(!length ? (base==0 && last==255 && !sealed) : base<length);
        assert(!running || (!fault && !done && length!=0 && pc>=base &&
                        pc<=length && pc<=({1'b0,last}+9'd1)));
        if(running && link_valid)
            assert(return_pc>=base && return_pc<=last && return_pc<length);
        assert(!fault || !done);
        assert(!drive_enable || running);
        assert(!( |(drive_enable & drive_value & open_drain)));
        assert(!isolated || (ENHANCED && sealed && length==256 && last<128));
        assert(!ENHANCED ? (!profile && !guard_en && !tbl_op) : 1'b1);
        assert(!(guard_en || tbl_op) || (running && isolated));
        assert(!guard_en || (guard_pc>=base && guard_pc<=last && guard_pc<length));
        assert(!tbl_op || (pc>base && f_have && f_address[7] && f_address[5:0]==rx[5:0]));
        if(running && in_exec && !returning)
            assert(f_have && f_address==pc[7:0]);
        if(isolated && memory_enable && memory_addr[7])
            assert(f_table && !append_ok && memory_addr=={insn[7:6],rx[5:0]});
        if(append_ok) assert(memory_enable && memory_addr==length && length<256 &&
                            !running && !sealed && !fault && rst_n);
        if(f_begin) assert(memory_enable && !append_ok && memory_addr==base);
        if(f_table) assert(memory_enable && !append_ok && memory_addr=={insn[7:6],rx[5:0]});
        if(f_guard) assert(memory_enable && !append_ok && memory_addr==guard_pc);
        if(f_return) assert(memory_enable && !append_ok && memory_addr==pc[7:0]);
        if(!rst_n) assert(!memory_enable && !publish && !snapshot && !tx_get && !rx_put);
        assert(publish==(f_op && insn==16'ha108));
        assert(snapshot==(f_op && (insn==16'ha107 || (insn>=16'ha110 && insn<=16'ha113))));
        if(publish) assert(publication=={x,y});
        if(snapshot) assert(inbox_sel==(insn==16'ha107 ? 1 : insn[1:0]));
        if(!f_op) assert(!tx_get && !rx_put && !publish && !snapshot);
        assert(tx_count<=2 && rx_count<=2);
        assert(tx_get==(f_queue && !insn[11] && tx_count!=0));
        assert(rx_put==(f_queue && insn[11] && rx_count<2));
        assert(first==$past(pin_in[3:0]) && synchronized==$past(first));
        if($past(f_stopped)) begin
            assert(!running && !done && !fault && !guard_en && !tbl_op && !drive_enable);
            assert(!link_valid && !tx_count && !rx_count && !stop_requested);
            assert(open_drain==15 && !filter_enable && !elapsed);
        end
        if($past(!rst_n || clearing || f_bad_seal))
            assert(!sealed && !profile && !length && upload_crc==16'hffff && !running);
        else begin
            if($past(append_ok)) assert(length==$past(length)+1);
            else assert(length==$past(length));
            if(!$past(append_ok)) assert(upload_crc==$past(upload_crc));
            assert(sealed==($past(sealed) || $past(f_seal)));
            assert(profile==($past(profile) || $past(f_select && f_ok)));
        end
        if($past(f_bad_seal)) assert(fault && !drive_enable);
        if($past(f_select)) begin
            assert(fault!= $past(f_ok));
            if($past(f_ok)) assert(profile && !running && !drive_enable);
        end
        if($past(f_begin))
            assert(running && pc==$past(base) && !guard_en && !tbl_op &&
                   !link_valid && !equal && !rx && !x && !y && !stop_requested);
        if(!$past(running) && running) assert($past(f_begin));
        if($past(f_bad_pc))
            assert(fault && !running && !drive_enable);
        if($past(f_bad_branch)) assert(fault && !running && !drive_enable);
        if($past(f_guard)) begin
            assert(!guard_en && !tbl_op && !elapsed && running && !fault && pc==$past(guard_pc));
            assert({drive_enable,drive_value,tx,rx,equal,x,y,link_valid}==
                   $past({drive_enable,drive_value,tx,rx,equal,x,y,link_valid}));
        end
        if($past(f_arm)) begin
            assert(guard_en && !fault && running && {guard_lane,guard_level,guard_pc}==
                   $past({insn[11:9],insn[7:0]}));
        end
        if($past(f_op && !isolated && ((op==4'hd && insn[8]) ||
                 insn==16'ha10a || insn[15:8]==8'ha5))) assert(fault && !running && !drive_enable);
        if($past(f_op && insn==16'ha10a && isolated)) assert(!guard_en && running && !fault);
        if($past(f_op && isolated && insn[15:8]==8'ha5 && !f_table))
            assert(fault && !running && !drive_enable);
        if($past(f_table)) begin
            assert(tbl_op && running && pc==$past(pc)+1 && !elapsed);
            assert({drive_enable,drive_value,tx,rx,equal}==$past({drive_enable,drive_value,tx,rx,equal}));
        end
        if($past(f_return)) begin
            assert(!tbl_op && running && pc==$past(pc) && {equal,tx}==$past(insn[8:0]));
            assert({drive_enable,drive_value,rx,x,y}==$past({drive_enable,drive_value,rx,x,y}));
        end
        if($past(rst_n)) assert(!(|(($past(drive_enable) & ~drive_enable) &
                                   (drive_value ^ $past(drive_value)))));
        if($past(f_op && op==2)) begin
            assert(drive_enable==$past((drive_enable & ~mask) | (mask & enable & ~(open_drain & value))));
            assert(!(|((drive_value ^ $past(drive_value)) & ~$past(mask))));
        end
        if($past(f_op && op==1)) begin
            assert(running);
            if($past(elapsed==imm)) assert(!elapsed && pc==$past(pc)+1);
            else assert(elapsed==$past(elapsed)+1 && pc==$past(pc));
        end
        if($past(f_op && op==3)) begin
            if($past(sampled[wait_lane]==wait_level)) assert(running && !elapsed && pc==$past(pc)+1);
            else if($past(elapsed==wait_limit)) assert(fault && !drive_enable);
            else assert(running && elapsed==$past(elapsed)+1 && pc==$past(pc));
        end
        if($past(f_queue && !queue_ready)) begin
            if($past(queue_expired)) assert(fault && !running && !drive_enable);
            else begin
                assert(running && pc==$past(pc));
                if($past(queue_forever)) assert(elapsed==$past(elapsed));
                else assert(elapsed==$past(elapsed)+1);
            end
        end
        if($past(f_op && (insn==0 || (insn==16'he001 && (stop_requested || request)))))
            assert(done && !running && !fault && !drive_enable && result==$past(rx));
        if($past(snapshot)) assert(equal==$past(inbox_valid) &&
                                  {x,y}==$past(inbox_valid ? inbox : 16'b0));
        if($past(f_op && insn>=16'ha114 && insn<=16'ha117))
            assert(equal==$past(inbox_fresh) && {x,y}==$past({x,y}));
    end
end

// Track the last command-port write to one arbitrary position. The index is
// universal in the proof. No content is assumed before loading the image.
(* anyconst *) reg [7:0] watched;
reg [15:0] supplied;
wire host_word = rst_n && !running && !fault && cmd_valid && cmd==2 &&
                 !sealed && length<256;
wire within_target = insn[7:0]>=base && insn[7:0]<=last && insn[7:0]<length;
wire ordinary_pin = insn[11:3]==0;
wire legal_txbit = ordinary_pin || (insn[11:5]==0 && insn[3] && insn[1:0]<3);
wire legal_a1 = insn[7:0]<=9 || (insn[7:0]==10 && isolated) ||
                (insn[7:0]>=16 && insn[7:0]<=23);
wire match_pin = sampled[insn[11:10]]==insn[9];
wire q_empty_or_full = insn[11] ? rx_count==2 : tx_count==0;
wire blocked_queue = q_empty_or_full && insn[10:0]!=2047 && elapsed==insn[10:0];
reg ref_fault, ref_end;
reg [8:0] ref_pc;
always @* begin
    ref_fault=0;
    ref_end=0;
    ref_pc=pc+9'd1;
    case(insn[15:12])
        0: begin ref_fault=insn!=0; ref_end=insn==0; end
        1: if(elapsed!=insn[11:0]) ref_pc=pc;
        2: ;
        3: if(!match_pin) begin ref_pc=pc; ref_fault=elapsed==insn[8:0]; end
        4: ref_fault=!ordinary_pin;
        5: ref_fault=!legal_txbit;
        6: ref_fault=insn<16'h6001 || insn>16'h60ff;
        7: begin
            ref_fault=insn>16'h70ff || !within_target || count==0;
            if(count>1) ref_pc=insn[7:0];
        end
        8: ref_fault=!ordinary_pin || sampled[insn[1:0]]!=insn[2];
        9: begin
            ref_fault=insn>16'h91ff || !within_target;
            if(insn<16'h9100 || equal) ref_pc=insn[7:0];
        end
        10: ref_fault=!(insn<16'ha100 || (insn[11:8]==1 && legal_a1) ||
                        (insn>=16'ha200 && insn<16'ha500) ||
                        (isolated && (insn==16'ha580 || insn==16'ha5c0)));
        11: begin
            ref_fault=link_valid || !within_target || insn>16'hb0ff ||
                      pc>=last || pc+9'd1>=length;
            ref_pc=insn[7:0];
        end
        12: begin ref_fault=insn!=16'hc000 || !link_valid; ref_pc=return_pc; end
        13: begin
            ref_fault=!within_target || (!isolated && insn[8]);
            if(!insn[8] && match_pin) ref_pc=insn[7:0];
        end
        14: begin
            ref_fault=insn!=16'he001;
            ref_end=insn==16'he001 && (stop_requested || (cmd_valid && cmd==12 && arg==0));
        end
        15: begin
            ref_fault=blocked_queue;
            if(q_empty_or_full) ref_pc=pc;
        end
    endcase
end
wire f_commit=f_op && !ref_fault && !ref_end;
wire f_writes_rx=f_commit && op==4;
wire f_writes_tx=f_commit && (op==5 || insn[15:8]==8'ha0 ||
                 insn==16'ha100 || insn==16'ha101 || insn==16'ha104 || insn==16'ha105 || tx_get);
wire f_writes_eq=f_commit && (insn==16'ha106 || insn==16'ha109 || insn[15:8]==8'ha2 ||
                 (insn>=16'ha114 && insn<=16'ha117) || snapshot);
wire f_writes_x=f_commit && (insn==16'ha102 || insn[15:8]==8'ha3 || snapshot);
wire f_writes_y=f_commit && (insn==16'ha103 || insn[15:8]==8'ha4 || snapshot);
always @(posedge clk) begin
    if(host_word && length==watched) supplied<=arg;
    if(f_seen) begin
        assert(append_ok==host_word);
        if(watched<length) begin
            assert(memory[watched]==supplied);
            if(f_have && f_address==watched) assert(insn==supplied);
            if(f_op && pc==watched) assert(insn==supplied);
        end
        if($past(f_table)) assert(f_address==$past({insn[7:6],rx[5:0]}));
        if($past(f_return && f_address==watched))
            assert({equal,tx}==$past(supplied[8:0]));
        if($past(f_op)) begin
            assert(fault==$past(ref_fault));
            assert(done==$past(ref_end));
            assert(running==$past(f_commit));
        end
        if($past(f_commit)) begin
            assert(pc==$past(ref_pc));
            if(!$past(f_writes_rx)) assert(rx==$past(rx));
            if(!$past(f_writes_tx)) assert(tx==$past(tx));
            if(!$past(f_writes_eq)) assert(equal==$past(equal));
            if(!$past(f_writes_x)) assert(x==$past(x));
            if(!$past(f_writes_y)) assert(y==$past(y));
            if($past(op!=2 && op!=5)) assert({pin_out,pin_oe}==$past({pin_out,pin_oe}));
            if($past(op!=11 && op!=12)) assert({link_valid,return_pc}==$past({link_valid,return_pc}));
            if($past(op!=6 && op!=7)) assert(count==$past(count));
            if($past(op==6)) assert(count==$past(insn[7:0]));
            if($past(op==7)) assert(count+1==$past(count));
            if($past(op==11)) assert(link_valid && return_pc==$past(pc)+1);
            if($past(op==12)) assert(!link_valid);
            if($past(op==4)) assert(rx==$past(direction ? {rx[6:0],sampled[lane]} :
                                                           {sampled[lane],rx[7:1]}));
            if($past(op==5)) begin
                assert(tx==$past(direction ? tx<<1 : tx>>1));
                assert(pin_oe[$past(lane)]==!$past(tx_bit && open_drain[lane]));
                assert(pin_out[$past(lane)]==$past(tx_bit && !open_drain[lane]));
                if($past(insn[3])) begin
                    assert(pin_oe[3]==!$past(insn[4] && open_drain[3]));
                    assert(pin_out[3]==$past(insn[4] && !open_drain[3]));
                end
            end
            case($past(insn))
                16'ha100: assert(tx==$past(staged_tx));
                16'ha101: assert(tx==$past(rx));
                16'ha102: assert(x==$past(rx));
                16'ha103: assert(y==$past(rx));
                16'ha104: assert(tx==$past(x));
                16'ha105: assert(tx==$past(y));
                16'ha106: assert(equal==$past(!(|((rx^y)&x))));
                16'ha109: assert(equal==$past(rx==x));
            endcase
            case($past(insn[15:8]))
                8'ha0: assert(tx==$past(insn[7:0]));
                8'ha2: assert(equal==$past(rx==insn[7:0]));
                8'ha3: assert(x==$past(insn[7:0]));
                8'ha4: assert(y==$past(insn[7:0]));
            endcase
        end
        if($past(f_commit && op==2))
            assert(((pin_out[3:0]^$past(value)) & pin_oe[3:0] & $past(mask))==0);
        if($past(f_commit && (stop_requested || request))) assert(stop_requested);
        if($past(f_begin)) assert(tx==$past(staged_tx) && count==0 && elapsed==0);
        if(f_op && (snapshot || (insn>=16'ha114 && insn<=16'ha117)))
            assert(inbox_sel==(insn==16'ha107 ? 1 : insn[1:0]));
        cover(f_op && op==12 && link_valid);
        cover(f_op && op==7 && count==1);
        cover(f_op && op==3 && match_pin && elapsed==insn[8:0] && elapsed!=0);
        cover(f_op && insn==16'he001 && request && !stop_requested);
        cover(f_op && insn==16'he001 && !request && stop_requested);
        cover(f_commit && insn==16'h501d && tx[7]);
        cover(f_commit && insn[15:8]==8'h91 && equal);
        cover(f_commit && insn[15:8]==8'h91 && !equal);
        cover(f_op && pc==watched && watched>0 && insn==16'ha108 && publication==16'h1234);
        cover($past(group_start) && f_op && insn==16'ha107 && inbox_valid);
    end
end
