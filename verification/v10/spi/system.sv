// SPDX-License-Identifier: Apache-2.0
`default_nettype none
module system_spi (
    input wire clk,live,cmd_valid,write_map,control,
    input wire [3:0] cmd,slot,
    input wire [15:0] arg,
    input wire [31:0] data,
    input wire [2:0] spi,
    output wire [7:0] oe,
    output wire miso,
    output wire fault,running,enabled,rejected,
    output wire [8:0] pc,
    output wire [15:0] insn,
    output wire [3:0] sampled,
    output wire fetch
);
wire [15:0] pi,po;
wire [7:0] drives,drives_en;
ppe_router #(.FULL(1)) router(
 .clk(clk),.live(live),.blocked(1'b0),.write_map(write_map),.control(control),.slot(slot),.data(data),
 .physical_in({5'd0,spi,8'd0}),.physical_out(po),.pad_oe(oe),
 .logical_in(pi),.logical_out({12'd0,drives[3:0]}),.logical_oe({12'd0,drives_en[3:0]}),
 .enabled(enabled),.stream(),.guard(),.rejected(rejected));
assign miso=po[11];
ppe_engine #(.ENHANCED(1)) engine(
 .clk(clk),.rst_n(live),.cmd_valid(cmd_valid),.cmd(cmd),.arg(arg),
 .pin_in({4'd0,pi[3:0]}),.pin_out(drives),.pin_oe(drives_en),
 .result(),.running(running),.done(),.fault(fault),
 .fifo_status(),.fifo_head(),.group_start(1'b0),
 .inbox(16'd0),.inbox_valid(1'b0),.inbox_fresh(1'b0),
 .inbox_sel(),.snapshot(),.publish(),.publication());
assign pc=engine.pc;
assign insn=engine.insn;
assign sampled=engine.sampled;
assign fetch=engine.memory_enable;
endmodule
