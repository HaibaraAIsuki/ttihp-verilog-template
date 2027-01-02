# SPDX-License-Identifier: Apache-2.0
"""Use the same CPU, registered request, decoding and RAM.
Cut the boot protocol at the image-full boundary for bounded tests only.
"""
from pathlib import Path
import shutil,sys
root=Path(sys.argv[1])/'src'
for f in ['picorv32','ppe_engine','ppe_sample_filter','stream','mac','router']:
    shutil.copy(root/(f+'.v'),f+'.v')
s=(root/'owned.v').read_text()
def edit(before,after):
    global s
    assert s.count(before)==1,before
    s=s.replace(before,after)
edit('nib<=0; loaded<=0; go<=0;', "nib<=0; loaded<=1024; go<=0;")
edit(' wire [31:0] ram,buf0,buf1;', ' wire [2:0] sample_id; wire [31:0] ram,buf0,buf1;')
edit("4'hf : strb,ram);","4'hf : strb,ram,sample_id);")
edit("d,strb,buf0);","d,strb,buf0,);")
edit("d,strb,buf1);","d,strb,buf1,);")
edit('output wire [31:0] q);','output wire [31:0] q,output wire [2:0] code);')
edit(' reg [31:0] r;',""" reg [31:0] r;
 (* anyconst *) reg [2:0] scenario;
 assign code=scenario;
 generate if(AW==10) begin
    initial begin
       assume(words[0]==32'h000042b7);
       assume(words[1]==32'h00100313);
       assume(words[2]=={7'b0,5'd6,5'd5,3'b010,scenario[2],2'b01,scenario[1:0],7'h23});
       assume(words[3]==32'h0000006f);
    end
 end endgenerate""")
edit("input wire clk, rst_n, input wire [7:0] ui, pads, raw_ui,","input wire rst_n, input wire [7:0] ui, pads, raw_ui,")
edit(" reg [31:0] shift;", " reg clk=0; always @($global_clock) clk<=!clk; reg [31:0] shift;")
anchor=' assign uo={go,loaded[10],bad,|trap,|fault,|active,finished};'
edit(anchor,anchor+'\n`include "short.vh"')
Path('owned.v').write_text(s)
