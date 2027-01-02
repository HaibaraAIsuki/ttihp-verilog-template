// SPDX-License-Identifier: Apache-2.0
// Model the single-core acknowledgment used in src/owned.v.
reg f_seen=0;
reg f_ack=0;
reg [4:0] f_idle=0;
always @(posedge clk) begin
  f_seen<=1;
  if (!f_seen) assume(!resetn);
  f_ack<=resetn && mem_valid && !f_ack;
  assume(mem_ready==f_ack);
  if(!resetn || trap || rvfi_valid)
      f_idle<=0;
  else
      f_idle<=f_idle+1;
  assert(f_idle<20);
  cover(f_idle==19 && rvfi_valid && !trap);
end
