// SPDX-License-Identifier: Apache-2.0
reg [3:0] phase=0;
always @(posedge clk) begin
    if(phase<6) phase<=phase+1;
    assert(phase<=6);
    if(phase>=1) assert(!fault && !done && !profile && !guard_en && !tbl_op && !drive_enable && base==0 && last==(phase==1 ? 255 : 0) && !pc);
    if(phase==1) assert(!length && !sealed && upload_crc==16'hffff && !running);
    if(phase>=2) assert(length==1 && memory[0]==16'h9000 && upload_crc==16'h05e4);
    if(phase==2) assert(!running && !sealed);
    if(phase>=3) assert(sealed);
    if(phase==3) assert(!running);
    if(phase>=4) assert(running && insn==16'h9000);
end
