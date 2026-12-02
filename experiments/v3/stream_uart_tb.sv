// Drive only the Tiny Tapeout pins. The host serial link is active while UART
// data moves. UART peer clocks have independently selected periods and phases.
`timescale 1ns/1ps
module stream_uart_tb;
    reg clk = 0, ena = 1, rst_n = 0;
    reg [7:0] ui_in = 1, uio_in = '1;
    wire [7:0] uo_out, uio_out, uio_oe;
    tt_um_haibara_ppe1 dut(.*);
    always #10 clk = ~clk;
    wire tx_line = uio_oe[0] ? uio_out[0] : 1'b1;
    reg [15:0] program_tx [0:10], program_rx [0:10];
    integer bit_clocks, rx_period, frame_count, seed;
    string txfile, rxfile;
    reg [7:0] bytes [0:1023];
    task automatic clocks(input integer n); repeat(n) @(negedge clk); endtask
    task automatic page(input [1:0] p);
        ui_in[4:3] = p;
        #1;
    endtask
    task automatic frame(input [3:0] c, input [15:0] argument);
        reg [23:0] command;
        integer k;
        begin
            command = {4'b0,c,argument};
            clocks(1); ui_in[2:0] = 3'b001; clocks(4);
            ui_in[2:0] = 3'b000; clocks(4);
            for (k=23; k>=0; k=k-1) begin
                ui_in[2:0] = {command[k], 2'b00}; clocks(4);
                ui_in[2:0] = {command[k], 2'b10}; clocks(4);
            end
            ui_in[2:0] = 3'b000; clocks(4);
            ui_in[0] = 1; clocks(7);
        end
    endtask
    task automatic load_image(input bit transmit);
        integer i;
        begin
            frame(1,0);
            for (i=0; i<11; i=i+1)
                frame(2,transmit ? program_tx[i] : program_rx[i]);
            frame(3,0);
        end
    endtask
    task automatic flags(input [7:0] wanted);
        begin
            page(1);
            if (uo_out !== wanted) $fatal(1,"flags expected=%02x got=%02x",wanted,uo_out);
        end
    endtask
    task automatic peer_rx;
        integer b,i;
        time start, prior;
        reg [7:0] data;
        begin
            prior = 0;
            for (b=0; b<frame_count; b=b+1) begin
                @(negedge tx_line);
                start = $time;
                if (b && start-prior != bit_clocks*200)
                    $fatal(1,"TX frame not contiguous at byte %0d, spacing=%0d ns",b,start-prior);
                prior = start;
                // Check actual line at start centre, all eight bit centres,
                // then the stop centre, using the peer's own clock.
                #(rx_period/2);
                if (tx_line !== 0) $fatal(1,"bad TX start at %0d",b);
                for (i=0; i<8; i=i+1) begin
                    #(rx_period); data[i] = tx_line;
                end
                #(rx_period);
                if (tx_line !== 1 || data !== bytes[b])
                    $fatal(1,"TX byte %0d expected=%02x got=%02x stop=%b",b,bytes[b],data,tx_line);
            end
        end
    endtask
    task automatic peer_tx(input integer n, input bit bad_last);
        integer b,i;
        begin
            // Shift the start edge off the engine's active edge.
            #7;
            for (b=0; b<n; b=b+1) begin
                uio_in[1]=0; #(rx_period);
                for (i=0; i<8; i=i+1) begin
                    uio_in[1]=bytes[b][i]; #(rx_period);
                end
                uio_in[1]=!(bad_last && b==n-1); #(rx_period);
            end
            uio_in[1]=1;
        end
    endtask
    task automatic put_stream;
        integer i;
        begin
            for (i=2; i<frame_count; i=i+1) begin
                page(2);
                while (!uo_out[1]) clocks(1);
                frame(8,{8'b0,bytes[i]});
            end
        end
    endtask
    task automatic get_stream;
        integer i;
        reg [7:0] value;
        begin
            for (i=0; i<frame_count; i=i+1) begin
                page(2);
                while (!uo_out[0]) clocks(1);
                page(3); value=uo_out;
                if(value !== bytes[i]) $fatal(1,"RX byte %0d expected=%x got=%x",i,bytes[i],value);
                frame(9,0);
            end
        end
    endtask
    integer i;
    reg [31:0] rnd;
    initial begin
        if (!$value$plusargs("tx=%s",txfile) || !$value$plusargs("rx=%s",rxfile) ||
            !$value$plusargs("bitclocks=%d",bit_clocks) || !$value$plusargs("period=%d",rx_period) ||
            !$value$plusargs("count=%d",frame_count) || !$value$plusargs("seed=%d",seed))
            $fatal(1,"missing plusargs");
        $readmemh(txfile,program_tx); $readmemh(rxfile,program_rx);
        if (frame_count<8 || frame_count>1024) $fatal(1,"invalid frame count");
        rnd=seed;
        for(i=0;i<frame_count;i=i+1) begin
            rnd = 32'd1664525*rnd+32'd1013904223; bytes[i] = rnd[23:16];
        end
        bytes[0]=0;bytes[1]=8'hff;bytes[2]=8'h55;bytes[3]=8'haa;
        clocks(4); rst_n=1; clocks(8); flags('ha0);
        load_image(1); frame(8,{8'b0,bytes[0]}); frame(8,{8'b0,bytes[1]});
        page(2); if(uo_out !== 8'h20) $fatal(1,"expected full TX FIFO");
        fork
            peer_rx();
            begin frame(5,11); put_stream(); end
        join
        flags('ha1); frame(6,0); flags('ha4);
        if(uio_oe !== 0) $fatal(1,"abort did not release output");
        load_image(0); frame(5,11);
        // Inject a narrow false start and a long idle. Both must rearm.
        uio_in[1]=0; #(rx_period/8); uio_in[1]=1; #(rx_period*3);
        fork peer_tx(frame_count,0); get_stream(); join
        flags('ha1); page(2);
        if(uo_out !== 8'h02) $fatal(1,"FIFO not empty after drain");
        // Never pop: store exactly two frames and fault on the third.
        peer_tx(3,0); clocks(4); flags('ha4); page(2);
        if(uo_out !== 8'h0b) $fatal(1,"RX overrun lost queue occupancy");
        page(3); if(uo_out !== bytes[0]) $fatal(1,"overrun damaged oldest byte");
        load_image(0); frame(5,11); peer_tx(1,1); clocks(4); flags('ha4);
        page(2); if(uo_out !== 8'h02) $fatal(1,"framing error enqueued a byte");
        $display("PASS %0d back-to-back TX+RX frames each, TFIFO/RFIFO/exceptions, engine bit=%0d clocks peer=%0dns seed=%0d",
                 frame_count,bit_clocks,rx_period,seed);
        $finish;
    end
    initial begin #500000000; $fatal(1,"streaming test timed out"); end
endmodule
