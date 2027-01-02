// SPDX-License-Identifier: Apache-2.0
// Legal one-engine transfer into an otherwise idle full router.
// One formal step is half a system clock. Commands are at the peripheral bus.
module release_check;
    reg clk=0;
    always @($global_clock) clk <= !clk;
    reg [5:0] t=0;
    always @(posedge clk) if (t!=40) t<=t+1;
    wire live = t>=2;
    wire [3:0] slot = t-2;
    (* anyconst *) reg [2:0] pad;
    (* anyconst *) reg level;
    wire map = t>=2 && t<18;
    wire control = t==18;
    wire [31:0] word_in=control ? 32'd1 :
                    slot=={1'b1,pad} ? 32'h108 : {28'b0,slot};
    wire [15:0] l_in, outs;
    wire [7:0] gate,drv,oe;
    wire enabled,stream,guard,rejected,running,fault,done;
    ppe_router #(.FULL(1)) router(.clk(clk), .live(live),
       .blocked(running || |oe),.write_map(map),.control(control),
       .slot(slot),.data(word_in),.physical_in(16'd0),
       .logical_out({8'b0,drv}),.logical_oe({8'b0,oe}),
       .logical_in(l_in),.physical_out(outs),.pad_oe(gate),
       .enabled(enabled),.stream(stream),.guard(guard),.rejected(rejected));
    // Push-pull. The release word asks for the opposite value with OE off.
    wire [19:0] op = t==21 ? 20'h30000 :
                     t==22 ? (level ? 20'h22111 : 20'h22101) :
                     t==23 ? (level ? 20'h22100 : 20'h22110) :
                     t==24 ? 20'h20000 :
                     t==25 ? 20'h50003 : 20'b0;
    ppe_engine #(.ENHANCED(1)) p(.clk(clk),.rst_n(live),
       .cmd_valid(|op),.cmd(op[19:16]),.arg(op[15:0]),
       .pin_in({4'd0,l_in[3:0]}),.pin_oe(oe),.pin_out(drv),
       .running(running),.fault(fault),.done(done),.group_start(1'b0),
       .inbox(16'b0),.inbox_valid(1'b0),.inbox_fresh(1'b0));
    wire data_out=outs[8+pad];
    always @(posedge clk) begin
        if(t>=21) assert(enabled && !stream && !guard && !rejected && !fault);
        if(t==27) begin
            assert(oe==1 && drv[0]==level);
            assert(gate==(8'b1<<pad) && data_out==level);
        end
        if(t==28) begin
            assert(oe==0 && drv[0]==level && gate==0);
            assert(data_out==$past(data_out));
        end
        if(t==29) assert(done && !running && gate==0);
    end
endmodule
