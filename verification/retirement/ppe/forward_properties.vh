// SPDX-License-Identifier: Apache-2.0
// Inserted through the FORMAL hook. No reset, instruction, environment,
// FIFO occupancy, memory content or command restrictions.
reg check_past=0;
wire seal_mismatch = rst_n && !fault && !running && !group_start && cmd_valid && cmd==13 &&
                     (length==0 || arg!=upload_crc);
wire push_host = rst_n && !fault && cmd_valid && cmd==8 && arg<256 && tx_count!=2;
wire pop_host = rst_n && cmd_valid && cmd==9 && !arg && rx_count!=0;
wire [7:0] tx_a_after = push_host && !(tx_rd^tx_count[0]) ? arg[7:0] : tx_a;
wire [7:0] tx_b_after = push_host && (tx_rd^tx_count[0]) ? arg[7:0] : tx_b;
wire [1:0] tx_num_after = tx_count+push_host;
wire [1:0] rx_num_after = rx_count-pop_host;
wire [99:0] shared_data = {result,rx,tx,x,y,equal,count,staged_tx,open_drain,
    filter_enable,return_pc,guard_pc,guard_level,guard_lane,rx_a,rx_b};
wire retaining_fault = fault && rst_n && !(cmd_valid && (cmd==1 || (cmd==11 && !arg)));
wire instruction_slot = running && !cmd_valid && !guard_hit && !returning && in_exec;

always @(posedge clk) begin
    check_past<=1;
    if (check_past && $past(retaining_fault)) assert(fault);
    if (check_past && (fault && !$past(fault) || $past(retaining_fault))) begin
        // Both the entry edge and further faulted edges must suppress these effects.
        assert(shared_data==$past(shared_data));
        assert(!$past(publish || snapshot || append_ok || tx_get || rx_put));
        assert(tx_a==$past(tx_a_after) && tx_b==$past(tx_b_after));
        assert(tx_rd==$past(tx_rd) && rx_rd==$past(rx_rd^pop_host));
        assert(tx_count==$past(tx_num_after) && rx_count==$past(rx_num_after));
        if ($past(seal_mismatch)) begin
            assert(!link_valid && !length && !profile && !sealed && !base &&
                   !fixed_window && last==255 && upload_crc==16'hffff);
        end else begin
            assert({link_valid,length,profile,sealed,base,fixed_window,last,upload_crc}==
                   $past({link_valid,length,profile,sealed,base,fixed_window,last,upload_crc}));
        end
    end
    if (check_past && fault && !$past(fault)) begin
        assert($past(rst_n && !group_start));
        assert(!running && !done && !drive_enable && !guard_en && !tbl_op && !stop_requested);
        assert(drive_value==$past(drive_enable & drive_value));
        reserved_a1: cover($past(instruction_slot && insn==16'ha118));
        reserved_tx: cover($past(instruction_slot && insn==16'h500b));
        bad_lookup: cover($past(instruction_slot && isolated && insn==16'ha500));
        invalid_return: cover($past(running && !cmd_valid && guard_hit && returning && !in_exec));
        invalid_seal: cover($past(seal_mismatch));
        malformed_command: cover($past(running && cmd_valid && cmd==15));
        pop_overlap: cover($past(running && pop_host && rx_count==2 && !guard_hit &&
                                 !returning && in_exec && insn==16'hf800 && elapsed==0));
        push_overlap: cover($past(running && push_host && !tx_count && !guard_hit &&
                                  !returning && in_exec && insn==16'hf000 && elapsed==0));
    end
end
