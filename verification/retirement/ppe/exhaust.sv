// SPDX-License-Identifier: Apache-2.0
// One direct execution edge per word. Deposits separate instruction decoding
// from command sequences, program loading and reachability from reset.
`timescale 1ns/1ps
module exhaust;
    reg clk=0;
    wire [7:0] oe, result;
    wire running, done, fault, snapshot, publish;
    ppe_engine #(.ENHANCED(1)) d(
        .clk(clk), .rst_n(1'b1), .cmd_valid(1'b0), .cmd(4'b0), .arg(16'b0),
        .pin_in(8'b0), .pin_oe(oe), .result(result), .running(running),
        .done(done), .fault(fault), .group_start(1'b0), .inbox(16'hac53),
        .inbox_valid(1'b1), .inbox_fresh(1'b1), .snapshot(snapshot), .publish(publish));

    reg v9[0:65535], b601[0:65535], accept;
    integer i, p, good, bad;
    initial begin
        $readmemh("v9.hex",v9);
        $readmemh("b601.hex",b601);
        for (p=0; p<2; p=p+1) begin
            good=0;
            bad=0;
            for (i=0; i<65536; i=i+1) begin
                d.running=1; d.done=0; d.fault=0; d.word_q=i;
                d.pc=0; d.base=0; d.last=p ? 127 : 255; d.length=256;
                d.fixed_window=p; d.sealed=1; d.profile=p; d.guard_en=0; d.tbl_op=0;
                // Even a malformed RET has a link, a malformed CALL never does.
                d.stop_requested=0; d.link_valid=(i[15:12]==12); d.return_pc=1;
                d.count=2; d.elapsed=0; d.staged_tx=8'h86; d.tx=8'haa; d.rx=8'hbb;
                d.tx_count=1; d.rx_count=0; d.tx_rd=0; d.rx_rd=0; d.tx_a=8'h7e;
                d.drive_value=4'h9; d.drive_enable=4'hd; d.open_drain=0;
                d.result=8'ha5; d.x=8'hca; d.y=8'hfe; d.equal=1;
                d.filter_enable=0;
                // Match EXPECT and WAIT. Both queues can progress.
                d.synchronized=(i[15:12]==8 ? i[2] : i[9]) ? 15 : 0;
                accept=p ? b601[i] : v9[i];
                #1;
                if (publish!==(i==16'ha108) ||
                    snapshot!==((i==16'ha107) || (i>=16'ha110 && i<=16'ha113)))
                    $fatal(1, "mailbox strobes profile=%d code=%h", p, i);
                if (!accept && {d.append_ok,d.tx_get,d.rx_put}!==3'b0)
                    $fatal(1, "memory or queue write profile=%d code=%h", p, i);
                clk=1; #1; clk=0;
                if (fault!==!accept)
                    $fatal(1, "profile=%d code=%h accept=%b fault=%b", p, i, accept, fault);
                if (!accept) begin
                    if ({running,done,oe,result,d.tx,d.rx,d.x,d.y,d.count,d.equal,d.link_valid} !==
                        {2'b0,8'b0,8'ha5,8'haa,8'hbb,8'hca,8'hfe,8'h02,1'b1,(i[15:12]==12)})
                        $fatal(1, "fault writeback profile=%d code=%h", p, i);
                    bad=bad+1;
                end else good=good+1;
            end
            $display("PASS profile=%0d accepted=%0d fault=%0d",p,good,bad);
        end
    end
endmodule
