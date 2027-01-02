// SPDX-License-Identifier: Apache-2.0
// Exercise the enhanced engine port only. Drive every case through reset and commands.
`timescale 1ns/1ps
`default_nettype none
module engine;
    reg clk=0, rst_n=0, valid=0;
    reg [3:0] cmd=0;
    reg [15:0] arg=0;
    wire [7:0] status, head, result;
    wire fault, running, done;
    ppe_engine #(.ENHANCED(1)) dut(
        .clk(clk), .rst_n(rst_n), .cmd_valid(valid), .cmd(cmd), .arg(arg),
        .pin_in(8'h01), .running(running), .done(done), .fault(fault),
        .fifo_status(status), .fifo_head(head), .result(result),
        .group_start(1'b0), .inbox(16'b0), .inbox_valid(1'b0), .inbox_fresh(1'b0));

    task tick;
        begin #1; clk=1; #1; clk=0; end
    endtask

    task send(input [3:0] code, input [15:0] value, input expected_fault);
        begin
            cmd=code; arg=value; valid=1;
            tick();
            valid=0;
            if (fault!==expected_fault)
                $fatal(1,"command %h argument %h fault %b expected %b",code,value,fault,expected_fault);
            if (fault && ({running,done,dut.drive_enable}!==6'd0))
                $fatal(1,"fault did not stop engine");
        end
    endtask

    integer x;
    initial begin
        tick();
        rst_n=1;
        for (x=1; x<=255; x=x+1) begin
            // CLEAR, CONFIG and DATA deliberately ignore the unused argument bits.
            send(1,{x[7:0],8'hff},0);
            if (running!==0 || dut.length!==0) $fatal(1,"CLEAR");
            send(3,{x[7:0],8'ha2},0);
            send(4,{x[7:0],8'h5a},0);
            if (dut.filter_enable!==10 || dut.open_drain!==2 || dut.staged_tx!==8'h5a)
                $fatal(1,"CONFIG or DATA");
            send(2,16'h9000,0);  // JUMP 0
            send(5,1,0);
            send(0,{x[7:0],8'hff},0); // NOP
            send(7,{x[7:0],8'hff},0); // READ
            if (running!==1 || dut.tx!==8'h5a || status[5:4]!==0 || status[1]!==1)
                $fatal(1,"START or empty TX");
            send(8,{x[7:0],8'h5a},1);
            if (dut.tx_count!==0 || dut.length!==1) $fatal(1,"malformed TXPUSH changed queue");
            send(11,0,0);            // PARK clears the fault and retains the program
            send(12,{x[7:0],8'h00},1);
            send(11,0,0);
            send(11,{x[7:0],8'h00},1);
            send(11,0,0);
            send(15,{x[7:0],8'hff},1);
            send(11,0,0);
            send(5,1,0);
            if (running!==1) $fatal(1,"restart");
            send(1,{x[7:0],8'hff},0);
            if (running!==0 || dut.length!==0) $fatal(1,"active CLEAR");

            // Legal push to empty, followed by a request concurrent with TXGET.
            send(2,16'hf000,0);      // TXGET 1
            send(2,16'he001,0);      // CHECKPOINT
            send(12,0,0);            // idle REQUEST does not post a stop
            if (status[6]!==0 || status[5:4]!==0 || status[1]!==1) $fatal(1,"idle request");
            send(8,x[7:0],0);
            if (status[5:4]!==1) $fatal(1,"legal TXPUSH");
            send(5,2,0);
            send(12,0,0);
            if (running!==1 || status[6]!==1 || status[5:4]!==0 || dut.tx!==x[7:0])
                $fatal(1,"legal REQUEST with TXGET");
            tick();
            if ({running,done,fault,status[6]}!==4'b0100) $fatal(1,"CHECKPOINT");
            send(5,2,0);
            tick();                  // TXGET 1 on empty times out
            if ({running,done,fault,status[5:4]}!==5'b00100) $fatal(1,"empty TXGET");

            // Populate RX through SAMPLE and RXPUT. A bad argument must fault
            // even when a byte is available and a legal pop would succeed.
            send(1,0,0);
            send(2,16'h4000,0);      // SAMPLE 0, LSB with synchronized lane zero high
            send(2,16'hf800,0);      // RXPUT 1
            send(2,0,0);             // END
            send(5,3,0);
            repeat (3) tick();
            if ({running,done,fault}!==3'b010 || status[3:2]!==1 || status[0]!==1 ||
                head!==8'h80 || result!==8'h80) $fatal(1,"RX setup");
            send(9,{x[7:0],8'h00},1);
            if (status[3:2]!==1 || status[0]!==1 || head!==8'h80 || result!==8'h80)
                $fatal(1,"bad RXPOP lost byte");
            send(9,0,1);             // host can drain RX while faulted
            if (status[3:2]!==0 || status[0]!==0 || head!==0) $fatal(1,"legal RXPOP");
            send(11,0,0);
            send(9,0,1);             // empty RXPOP faults despite a legal argument
        end
        $display("PASS %0d high bytes with legal and rejected queue and stop controls",x-1);
        $finish;
    end
endmodule
`default_nettype wire
