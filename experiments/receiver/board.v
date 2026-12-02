`default_nettype none

// USER1 only. Keep TCK <= 1 MHz and poll status after execution settles.
module board(input wire clk);
    wire capture, shift, update, selected, drck, tdi;
    wire [31:0] status;
    reg [31:0] packet;
    BSCANE2 #(.JTAG_CHAIN(1)) host (
        .CAPTURE(capture), .SHIFT(shift), .UPDATE(update), .SEL(selected),
        .DRCK(drck), .TDI(tdi), .TDO(packet[0])
    );
    always @(posedge drck) begin
        if (capture) packet <= status;
        else if (shift) packet <= {tdi, packet[31:1]};
    end

    // The packet remains stable across UPDATE until the next capture.
    (* ASYNC_REG = "TRUE" *) reg [1:0] sync_update = 0;
    reg previous = 0;
    always @(posedge clk) begin
        sync_update <= {sync_update[0], selected && update};
        previous <= sync_update[1];
    end
    fixture test_logic (.clk(clk), .write_cmd(sync_update[1] && !previous),
                        .command(packet), .status(status));
endmodule
