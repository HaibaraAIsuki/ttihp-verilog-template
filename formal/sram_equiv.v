// Gold uses the portable one-port contract. Gate uses the unmodified vendor
// functional model with the exact pin constants from the ASIC candidate.
module gold(input clk,men,wen,input [7:0] addr,input [15:0] din,output reg [15:0] q);
reg [15:0] memory[0:255];
always @(posedge clk) if(men) begin
    if(wen) memory[addr] <= din;
    else q <= memory[addr];
end
endmodule
module gate(input clk,men,wen,input [7:0] addr,input [15:0] din,output wire [15:0] q);
RM_IHPSG13_1P_256x16_c2_bm_bist macro(.A_CLK(clk),.A_MEN(men),.A_WEN(wen),.A_REN(!wen),
 .A_ADDR(addr),.A_DIN(din),.A_DOUT(q),.A_BM(16'hffff),.A_DLY(1'b1),.A_BIST_EN(1'b0),
 .A_BIST_CLK(1'b0),.A_BIST_ADDR(8'd0),.A_BIST_BM(16'd0),.A_BIST_DIN(16'd0),.A_BIST_MEN(1'b0),
 .A_BIST_REN(1'b0),.A_BIST_WEN(1'b0));
endmodule
