// Include the complete base ISA, loader, CRC, filter and FIFO properties.
`include "sram_c_properties.vh"
`ifndef PPE_LAST_WORD
genvar pin;
generate for(pin=0;pin<4;pin=pin+1) begin : f_pad
    always @(posedge clk) if(history[0]) begin
        // The combinational Tiny Tapeout deselection/reset gate has a
        // separate timing contract. All normal release edges hold pad data.
        if ($past(rst_n && drive_enable[pin]) && !drive_enable[pin])
            assert($stable(drive_value[pin]));
        if (running && open_drain[pin]) assert(!drive_value[pin]);
        if (drive_enable[pin] && open_drain[pin])
            assert(!drive_value[pin]);
        if (drive_enable[pin] && open_drain[pin] && !$past(drive_enable[pin]))
            assert(!$past(drive_value[pin]));
        if ($past(!running && !drive_enable[pin]))
            assert(!drive_value[pin]);
        cover($past(execute && op == I_DRIVE && drive_enable[pin] && drive_value[pin])
              && !drive_enable[pin] && drive_value[pin]);
        cover($past(execute && terminal_op && drive_enable[pin] && drive_value[pin])
              && !running && !drive_enable[pin] && drive_value[pin]);
        cover($past(parking && rst_n && drive_enable[pin] && drive_value[pin])
              && open_drain[pin] && !drive_enable[pin] && drive_value[pin]);
    end
end endgenerate
`endif
