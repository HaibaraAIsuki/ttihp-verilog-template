// SPDX-License-Identifier: Apache-2.0
module formal_top(input wire [7:0] ui,pads,input wire ena,reset_n);
  reg clk=0;
  always @($global_clock) clk<=!clk;
  tt_um_haibara_ppe1_cplus chip(.clk(clk),.ena(ena),.rst_n(reset_n),.ui_in(ui),.uio_in(pads));
endmodule
