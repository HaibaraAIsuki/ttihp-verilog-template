// Synchronous test driver for the public 24-bit Tiny Tapeout serial link.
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
