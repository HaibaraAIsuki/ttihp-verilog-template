# SPDX-License-Identifier: Apache-2.0
"""Generate a bounded check for one-at-a-time private uploads and one FIRE.
Start from the engine command boundary. No CPU or serial loader timing inference."""
from pathlib import Path
import sys, shutil, binascii
d=Path(__file__).resolve().parent
out=Path(sys.argv[2])
out.mkdir()
f=Path(sys.argv[1])
for file in ['ppe_engine.v','ppe_sample_filter.v','forward_properties.vh']:
    shutil.copyfile(f/file, out/file)
soc=(f/'fixture.sv').read_text()
core=soc[soc.index(' wire [7:0] active'):soc.index('// Sampled values')]
tail=soc[soc.index('module ppe_mailboxes'):]
image=[0xd705,0xa580,0x5004,0,0xe000,0x2101,0]+[0]*121+[0x80]+[0]*127
assert len(image)==256
crc=binascii.crc_hqx(b''.join(i.to_bytes(2,'big') for i in image),65535)
prefix="""`default_nettype none
module check(input wire clk);
localparam N=4, FIRE_TICK=1042;
reg [10:0] tick=0;
always @(posedge clk) tick<=tick+1;
wire live=tick!=0, leased=1, quiet=0, stream_mode=0, deny=0, control=0, config_map=0;
(* anyconst *) reg [3:0] hit;
wire [7:0] pads=0;
wire [15:0] pdata,pen;
wire [15:0] pulse={2'b0,hit[3],3'b0,hit[2],3'b0,hit[1],3'b0,hit[0],1'b0};
wire [15:0] inputs=tick==FIRE_TICK+1 ? pulse : 0;
wire [1:0] wide=0;
wire [7:0] wide_tx,wide_en;
genvar i;
wire [1:0] unit=tick<=260 ? 0 : tick<=520 ? 1 : tick<=780 ? 2 : 3;
wire [10:0] pos=tick-1-(unit*260);
reg [31:0] a,d;
always @* begin
    a=0; d=0;
    if(tick>=1 && tick<=1040) begin
       a=32'h4080+4*unit;
       case(pos)
"""
for k,w in enumerate(image):
    if w:prefix+=f"         {k}: d=32'h2{w:04x};\n"
prefix+=f"         256: d=32'hd{crc:04x};\n"
prefix+="""
         257: d=32'ha0600;
         258: d=32'heb601;
         259: d=32'h30000;
         default: d=32'h20000;
       endcase
    end
    if(tick==1041) begin a=32'h4028; d=15; end
    if(tick==1042) begin a=32'h402c; d=1; end
end
wire issue=a!=0, io=a[31:8]==24'h40;
wire [3:0] strb=15;
wire [3:0] targets={a==32'h408c,a==32'h4088,a==32'h4084,a==32'h4080};
"""
suffix="""
always @(posedge clk) begin
    if(tick==FIRE_TICK) assert(launches==15 && member_ready==15);
    if(tick>=FIRE_TICK && tick<=FIRE_TICK+6)
        assert(!fault && !publish && !snapshot && !mail_valid);
    if(tick>FIRE_TICK && tick<FIRE_TICK+5)
        assert(active==15 && !pen);
    if(tick==FIRE_TICK+5) begin
        assert(active==15 && pen==16'h1111 && tx[3:0]==~hit);
        cover(active==15 && pen==16'h1111 && hit==4'b0101 && tx[3:0]==4'b1010);
    end
    if(tick==FIRE_TICK+6) assert(done==15 && !active && !pen);
end
endmodule
"""
(out/'group.sv').write_text(prefix+core+suffix+tail)
(out/'group.sby').write_text("""[tasks]
check
reach
[options]
check: mode bmc
check: skip 1041
reach: mode cover
depth 1050
[engines]
smtbmc boolector
[script]
read -formal -sv -DPPE_PORTABLE_RAM group.sv ppe_engine.v ppe_sample_filter.v
prep -top check
[files]
group.sv
ppe_engine.v
ppe_sample_filter.v
forward_properties.vh
""")
