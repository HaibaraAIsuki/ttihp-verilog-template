// SPDX-License-Identifier: Apache-2.0
   localparam [31:0] RECIPE=@RECIPE@;
   wire [6:0] residue = addr - {group_number[1:0],5'b0} + group_number[6:0] -
                        3*i - group_number[20:17]*(2*i+1);
   wire [6:0] checked_addr;
   wire wire_sck,wire_mosi,sample;
   rate_lane #(.L(i)) actual(.clk(clk),.init(1'b0),.start(bench_start),.commit(bench_commit),
     .setting(RECIPE),.seqno(group_number),.seed({seed_msb[i],residue}),
     .data(data),.enabled(drive),.pad(data),.invert_check(1'b0),
     .sck(wire_sck),.mosi(wire_mosi),.done(bench_done[i]),.address(checked_addr),
     .sample_pulse(sample),.bad(),.earlybad(),.report(),.captured());
   reg mismatch=0;
   assign bench_error[i]=mismatch;
   always @(posedge clk) begin
     if(checked_addr!=addr || select_n==bench_selected) mismatch<=1;
     if(tick>START && (wire_sck!=sck || wire_mosi!=mosi ||
        bench_done[i]!=(tick>LAST) ||
        sample!=(!select_n && !sck && counter==0 && bits>=24 && bits<32)))
       mismatch<=1;
   end
