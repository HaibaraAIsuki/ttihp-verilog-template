// SPDX-License-Identifier: Apache-2.0
// No direct internal state setup in this test. Exercise both SEAL paths from reset.
`timescale 1ns/1ps
module seal;
    reg clk = 0, rst_n = 0, valid = 0;
    reg [3:0] cmd = 0;
    reg [15:0] arg = 0;
    wire [7:0] status, oe;
    wire fault, running;
    ppe_engine #(.ENHANCED(1)) d(
        .clk(clk), .rst_n(rst_n), .cmd_valid(valid), .cmd(cmd), .arg(arg),
        .pin_in(8'b0), .pin_oe(oe), .running(running), .fault(fault),
        .fifo_status(status), .group_start(1'b0), .inbox(16'b0),
        .inbox_valid(1'b0), .inbox_fresh(1'b0));

    task tick;
        begin #1; clk=1; #1; clk=0; end
    endtask
    task send(input [3:0] op, input [15:0] value);
        begin
            valid=1; cmd=op; arg=value;
            tick();
            valid=0;
        end
    endtask
    task check(input want_fault, input want_running, input retained);
        begin
            if ({fault,running,status[7],d.profile,d.length,oe} !==
                {want_fault,want_running,retained,retained,retained ? 9'd256 : 9'd0,8'b0})
                $fatal(1, "state after cmd=%h arg=%h fault=%b running=%b sealed=%b profile=%b length=%d oe=%h",
                    cmd, arg, fault, running, status[7], d.profile, d.length, oe);
        end
    endtask

    // CRC-16/CCITT-FALSE over JUMP 0 then 255 END words, high byte first.
    localparam [15:0] CRC = 16'h755d;
    initial begin
        tick();
        rst_n=1;
        send(2,16'h9000);
        repeat (255) send(2,0);
        send(13,CRC);
        send(10,0);          // WINDOW [0,0]
        send(14,16'hb601);
        check(0,0,1);
        send(5,256);
        repeat (2) tick();
        check(0,1,1);
        send(13,CRC^1);      // While running, this is a command fault.
        check(1,0,1);
        send(13,CRC^1);      // Already faulted, so the command is ignored.
        check(1,0,1);
        send(11,0);          // PARK and restart the preserved image.
        check(0,0,1);
        send(5,256);
        repeat (2) tick();
        check(0,1,1);
        send(11,0);
        send(13,CRC^1);      // The same mismatch now invalidates the image.
        check(1,0,0);
        send(11,0);
        check(0,0,0);
        send(5,256);         // PARK could clear the fault but cannot restore the image.
        check(1,0,0);
        $display("PASS SEAL running faulted parked idle restart");
    end
endmodule
