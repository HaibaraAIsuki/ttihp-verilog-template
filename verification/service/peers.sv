// SPDX-License-Identifier: Apache-2.0
// Symbolic lane addresses are independent. Invert the fixture's modulo-128
// address calculation to produce a seed for each address and group number.
// A common physical seed is a subset of these cases.
 (* anyconst *) reg [18:0] other_bits;
 (* anyconst *) reg [3:0] seed_msb;
 wire [20:0] group_number = {other_bits[18:15], 1'b@GAP@, other_bits[14:7],
                            1'b@OFFSET@, other_bits[6:0]};
 wire [3:0] bench_done, bench_error;
 wire bench_selected, bench_start, bench_commit;
 controller replay_ctl(clk,group_number,bench_done,bench_selected,bench_start,bench_commit);
 reg overlap=0;
 always @(posedge clk) begin
   if(oe[7:4]==15) overlap<=1;
   if((tick==START)!=bench_start || (tick==FINISH-1)!=bench_commit)
     schedule_error<=1;
 end
