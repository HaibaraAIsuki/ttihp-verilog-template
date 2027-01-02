// SPDX-License-Identifier: Apache-2.0
// A normal-order, left-shifting CRC observer. Bit zero is sent first.
// This model handles the configurable error-detection polynomial. For
// reflected Ethernet 0xedb88320, the normal polynomial is 0x04c11db7.
function automatic [31:0] mirror;
    input [31:0] value;
    integer k;
    begin
        for(k=0;k<32;k=k+1) mirror[k]=value[31-k];
    end
endfunction
function automatic [31:0] advance_normal;
    input [31:0] state_in, normal_poly;
    input [3:0] word;
    reg [31:0] t;
    integer k;
    begin
        t=state_in;
        for(k=0;k<4;k=k+1) begin
            if (t[31]!=word[k]) t=(t<<1)^normal_poly;
            else t=t<<1;
        end
        advance_normal=t;
    end
endfunction
