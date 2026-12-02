// FPGA-only test equipment. The TT design sees the same top level as on ASIC.
// SPDX-License-Identifier: Apache-2.0
`default_nettype none
module board(input wire clk);
    wire capture, shift, update, selected, drck, tdi;
    reg [31:0] packet;
    wire [31:0] response;
    BSCANE2 #(.JTAG_CHAIN(1)) usb_debug(
        .CAPTURE(capture), .SHIFT(shift), .UPDATE(update), .SEL(selected),
        .DRCK(drck), .TDI(tdi), .TDO(packet[0])
    );
    always @(posedge drck)
        if (capture) packet <= response;
        else if (shift) packet <= {tdi,packet[31:1]};

    // Measured host TCK <= 1 MHz. The command remains stable after UPDATE
    // for many system clock edges, and response remains stable until read.
    (* ASYNC_REG = "TRUE" *) reg [1:0] synced = 2'b00;
    reg previously_high = 0;
    always @(posedge clk) begin
        synced <= {synced[0],selected && update};
        previously_high <= synced[1];
    end
    // A second, independent FTDI/JTAG clock domain stimulates receiver pins
    // through actual USB scans. The 50 MHz DUT is never clocked by this chain.
    wire cap2, shift2, sel2, drck2, tdi2;
    wire [7:0] sampled_pins;
    reg [7:0] incoming, outgoing, symbol;
    reg [2:0] bit_count;
    BSCANE2 #(.JTAG_CHAIN(2)) raw_data(
        .CAPTURE(cap2), .SHIFT(shift2), .SEL(sel2), .DRCK(drck2),
        .TDI(tdi2), .TDO(outgoing[0])
    );
    always @(posedge drck2) begin
        if (cap2) begin
            bit_count <= 0;
            symbol <= 0;
            outgoing <= sampled_pins;
        end else if (shift2) begin
            incoming <= {tdi2,incoming[7:1]};
            bit_count <= bit_count + 1'b1;
            if (bit_count==7) begin
                symbol <= {tdi2,incoming[7:1]};
                outgoing <= sampled_pins;
            end else outgoing <= {1'b0,outgoing[7:1]};
        end
    end
    harness bench(.clk(clk), .strobe(synced[1] && !previously_high),
                  .request(packet), .response(response),
                  .async_symbol(sel2 && shift2 ? symbol : 8'h00), .sampled_pins(sampled_pins));
endmodule
`default_nettype wire
