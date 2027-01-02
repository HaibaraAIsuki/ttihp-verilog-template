// SPDX-License-Identifier: Apache-2.0
// Exercise every word through the command port. The input lane remains symbolic.
// No assumptions on SRAM, registers, pin history or internal control state.
module boundary(input wire clk, input wire lane);
    reg [9:0] t = 0;
    always @(posedge clk) t <= t + 1'b1;
    wire [7:0] pin_out, pin_oe, fs;
    wire running, fault, done, publish, snapshot;
    reg [15:0] word;
    always @* case(t)
        1: word = 16'h2111;  // drive lane 0 high
        2: word = 16'hd701;  // guard lane 1 high, redirect to 1
        3: word = 16'ha580;  // request table word 128 at the window end
        129: word = 16'ha108; // data resembling PUBLISH, never an opcode
        193: word = 16'h2111;
        default: word = 0;
    endcase
    wire [19:0] request = t <= 256 ? {4'd2,word} :
                          t == 257 ? 20'hd46ea :
                          t == 258 ? 20'ha0200 :
                          t == 259 ? 20'heb601 :
                          t == 260 ? 20'h30000 :
                          t == 261 ? 20'h50100 : 20'h00000;
    ppe_engine #(.ENHANCED(1)) dut (
        .clk(clk),.rst_n(t!=0),.cmd_valid(t>0 && t<=261),
        .cmd(request[19:16]),.arg(request[15:0]),.pin_in({6'b0,lane,pin_out[0]}),
        .group_start(1'b0),.inbox(16'b0),.inbox_valid(1'b0),.inbox_fresh(1'b0),
        .running(running),.fault(fault),.done(done),.fifo_status(fs),
        .pin_out(pin_out),.pin_oe(pin_oe),.publish(publish),.snapshot(snapshot)
    );
    reg [3:0] history;
    always @(posedge clk) begin
        history <= {history[2:0],lane};
        if(t==262) assert(fs[7] && running && !fault);
        if(t>=263 && t<=265) assert(running && pin_out==1 && pin_oe==1 && !fault);
        if(t==265) assert(!publish && !snapshot);
        // At t=264 and 265 the two synchronizer stages supply lanes from
        // t=262 and 263. A low at t=264 issues the table read.
        if(t==266 && !history[3]) begin
`ifdef STRICT
            assert(fault && !running && !pin_oe);
`else
            if(history[2]) assert(!fault && running && pin_oe==1 && pin_out==1);
            else assert(fault && !running && !pin_oe);
`endif
        end
    end
endmodule
