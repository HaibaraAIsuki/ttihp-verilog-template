# SPDX-License-Identifier: Apache-2.0
"""Cut the frozen one-hart SRAM bus at the CPU port and boot write boundary."""
from pathlib import Path
import hashlib, sys

s = Path("owned.v").read_text()
def once(x, before, after):
    if x.count(before) != 1:
        raise RuntimeError(before)
    return x.replace(before, after)
def section(a,b):
    i=s.index(a)
    return s[i:s.index(b,i)]

h = """`default_nettype none
module unit(input wire clk,rst_n,go,upload,request,
    input wire [10:0] loaded, input wire [31:0] payload, address, value,
    input wire [3:0] lanes, input wire [31:0] unused_status);
 localparam CPUS=1, N=4, EXTRA=2;
 (* anyconst *) reg [9:0] pidx;
 (* anyconst *) reg [8:0] sidx;
 wire [31:0] pview,sview;
 reg [1:0] finished;
 reg bad;
"""
h+=section(" wire live=rst_n", " always @(posedge clk) begin")
h+=section(" wire [1:0] valid,trap;", " wire [N-1:0] command_hit")
h+="`ifdef REAL_CPU\n"+section(" wire [N-1:0] command_hit", " reg [1:0] finished;")
h+="""`else
 assign valid={1'b0,request};
 assign addr[0]=address;
 assign wd[0]=value;
 assign be[0]=lanes;
 assign trap=0;
 assign addr[1]=0;
 assign wd[1]=0;
 assign be[1]=0;
`endif
"""
# Preserve both SRAM decoders, response mux, acknowledges and sticky flags.
# The status calculation is outside the SRAM read path.
h+=section(" wire [31:0] ram,buf0,buf1;", "    if(a[7:5]==2) status")
h+="    status<=unused_status;\n"
h+=section("    if(io && a[7:0]==4", " assign uo=")
h+=' `include "check.vh"\nendmodule\n'
h+=s[s.index("module bank #"):]
# Read-only observation ports. No new connection drives a DUT register.
h=once(h, "4'hf : strb,ram);","4'hf : strb,ram,pidx,pview);")
h=once(h, "d,strb,buf0);","d,strb,buf0,sidx,sview);")
h=once(h, "output wire [31:0] q);","output wire [31:0] q, input wire [AW-1:0] watch, output wire [31:0] tap);")
h=once(h, " assign q=r;", " assign q=r; assign tap=words[watch];")
h=once(h, "define PORTS .A_CLK(clk)", "define PORTS .watch(watch),.tap(tap),.A_CLK(clk)")
Path("unit.sv").write_text(h)
if len(sys.argv)>1:
    pdk=Path(sys.argv[1])
    vendor=""
    for suffix,width in [('core_behavioral_bm_bist','P_ADDR_WIDTH'),('1024x32_c2_bm_bist','10'),('512x32_c2_bm_bist','9'),('256x16_c2_bm_bist','8')]:
        path=pdk/f"RM_IHPSG13_1P_{suffix}.v"
        raw=path.read_bytes()
        print(hashlib.sha256(raw).hexdigest(),path.name)
        model=raw.decode()
        if width=='P_ADDR_WIDTH':
            model=once(model, '(A_ADDR,','(watch,tap,A_ADDR,')
            model=once(model, 'assign A_DOUT=','assign tap=memory[watch];\nassign A_DOUT=')
        else:
            model=once(model,'bm_bist (\n    A_CLK,','bm_bist (\n    watch,tap,A_CLK,')
            model=model.replace('.A_CLK(A_CLK),','.watch(watch),.tap(tap),.A_CLK(A_CLK),')
            assert model.count('.watch(watch)')==1
        end=model.index(');',model.index('module '))+2
        dw='P_DATA_WIDTH' if width=='P_ADDR_WIDTH' else ('16' if width=='8' else '32')
        model=model[:end]+f'\ninput wire [{width}-1:0] watch; output wire [{dw}-1:0] tap;'+model[end:]
        vendor+=model+'\n'
    Path('models.v').write_text(vendor)

    engine=Path('ppe_engine.v').read_text()
    branches=engine.split(chr(96)+'ifdef PPE_PORTABLE_RAM')[1].split(chr(96)+'endif')[0]
    portable,macro=branches.split(chr(96)+'else')
    macro=once(macro,'.A_CLK(clk)', '.watch(watch),.tap(mview),.A_CLK(clk)')
    macro=once(macro,'.A_DOUT(insn)', '.A_DOUT(mout)')
    Path("branches.vh").write_text(portable+macro)
