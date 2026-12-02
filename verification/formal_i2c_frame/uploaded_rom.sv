// SPDX-License-Identifier: Apache-2.0
// Specialize only the memory contents for a *single verified sequential upload*.
// No memory read before a verified write has a specified initial value.
`default_nettype none
module RM_IHPSG13_1P_256x16_c2_bm_bist(
    input wire A_CLK,A_MEN,A_WEN,A_REN,A_DLY,
    input wire[7:0] A_ADDR,input wire[15:0] A_DIN,A_BM,
    output reg[15:0] A_DOUT,
    input wire A_BIST_CLK,A_BIST_EN,A_BIST_MEN,A_BIST_WEN,A_BIST_REN,
    input wire[7:0] A_BIST_ADDR,input wire[15:0] A_BIST_DIN,A_BIST_BM);
    reg[8:0] loaded=0;
    (* anyseq *)reg[15:0] unconstrained_word;
    function automatic[15:0] image(input[5:0] a);
        begin case(a)
`include "image.vh"
            default:image=0;
        endcase end
    endfunction
    always @(posedge A_CLK)begin
        assert(!A_BIST_EN && A_DLY);
        if(A_MEN && A_WEN)begin
            assert(!A_REN && A_BM==16'hffff && loaded<`WORDS);
            assert({1'b0,A_ADDR}==loaded && A_DIN==image(A_ADDR[5:0]));
            loaded<=loaded+1'b1;
        end else if(A_MEN && A_REN)begin
            if({1'b0,A_ADDR}<loaded && A_ADDR<`WORDS)A_DOUT<=image(A_ADDR[5:0]);
            else A_DOUT<=unconstrained_word;
        end
    end
endmodule
`default_nettype wire
