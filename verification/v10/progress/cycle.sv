// SPDX-License-Identifier: Apache-2.0
// Witness that a legal program need never finish, even with a live clock.
module cycle_example(input wire clk, input wire [7:0] pins);
    reg [3:0] t=0;
    always @(posedge clk) if (t<6) t<=t+1;
    wire [19:0] cmd=t==1 ? 20'h29000 : t==2 ? 20'hd05e4 : t==3 ? 20'h50001 : 0;
    wire running,done,fault;
    wire [7:0] flags,oe;
    ppe_engine #(.ENHANCED(1)) p(
        .clk(clk),.rst_n(t!=0),.cmd_valid(|cmd),.cmd(cmd[19:16]),.arg(cmd[15:0]),
        .pin_in(pins),.group_start(1'b0),.inbox(16'b0),.inbox_valid(1'b0),.inbox_fresh(1'b0),
        .running(running),.done(done),.fault(fault),.fifo_status(flags),.pin_oe(oe));
    always @(posedge clk) begin
        assert(t<=6);
        if(t>=4) assert(running && !done && !fault && flags[7] && !oe);
        cover(t==6 && running && flags[7]);
    end
endmodule
