// SPDX-License-Identifier: Apache-2.0
// An independent big-endian CCITT word checksum using two byte updates.
// Fold the high-byte feedback before applying taps at bits 12, 5, and 0.
function automatic [15:0] f_ccbyte(input [15:0] s,input [7:0] data_byte);
    reg [15:0] mix;
    begin
        mix={8'd0,s[15:8]^data_byte};
        mix=mix^(mix>>4);
        f_ccbyte=(s<<8)^(mix<<12)^(mix<<5)^mix;
    end
endfunction
wire [15:0] f_step_crc=f_ccbyte(f_ccbyte(upload_crc,arg[15:8]),arg[7:0]);
always @(posedge clk) begin
    if(f_seen && $past(host_word)) assert(upload_crc==$past(f_step_crc));
    if(f_seen && $past(f_seal && !f_bad_seal)) assert(sealed && !fault);
end
