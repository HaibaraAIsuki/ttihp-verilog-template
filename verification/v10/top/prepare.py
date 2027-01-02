# SPDX-License-Identifier: Apache-2.0
import pathlib as p,sys,shutil
h=p.Path(__file__).resolve().parent
s=p.Path(sys.argv[1])/'src'
def once(txt,old,new):
    assert txt.count(old)==1,old
    return txt.replace(old,new)
for f in ('picorv32.v','ppe_engine.v','ppe_sample_filter.v','stream.v','mac.v','router.v'):
    shutil.copy(s/f,f)
for f in h.iterdir():
    if f.suffix in ('.vh','.sv','.sby'):shutil.copy(f,f.name)
top=(s/'tt_um_haibara_ppe1_cplus.v').read_text()
soc=(s/'owned.v').read_text()
def expose():
    return dict(f_words=('10:0','loaded'),f_nib=('2:0','nib'),f_shift=('31:0','shift'),
        f_push=('','push'),f_upload=('','upload'),f_write_addr=('9:0','wordidx'),f_write_data=('31:0','payload'))
ports=expose()
decl=''.join('wire '+('['+w+'] ' if w else '')+n+';\n' for n,(w,v) in ports.items())
export=decl.replace('wire ','output wire ').replace(';\n',',\n')
soc=once(soc,' input wire clk, rst_n, input wire [7:0] ui, pads, raw_ui,',export+' input wire clk, rst_n, input wire [7:0] ui, pads, raw_ui,')
top=once(top,'    bench #(',decl+'    bench #(')
top=once(top,' soc (',' soc (\n'+''.join('   .'+n+'('+n+'),\n' for n in ports))
top=once(top,'endmodule','`include "boot.vh"\nendmodule')
anchor=' assign uo={go,loaded[10],bad,|trap,|fault,|active,finished};'
soc=once(soc,anchor,anchor+'\n'+''.join(' assign '+n+'='+v+';\n' for n,(w,v) in ports.items())+'\n`ifdef GLUE\n`include "glue.vh"\n`endif\n')
p.Path('top.v').write_text(top)
p.Path('owned.v').write_text(soc)
p.Path('forward_properties.vh').touch()
top=top.replace('`include "boot.vh"','''`ifdef BOOT
`include "boot.vh"
`else
reg f_init=0;
always @(posedge clk) begin
    if(!f_init) assume(!selected);
    f_init<=1;
end
`endif''')
# Expose the four per-reader masks only on the disposable model. All
# sixteen relationships must hold before the selector changes.
soc=once(soc, ' ppe_mailboxes bank_mail(', """ wire [15:0] f_unread;
 ppe_mailboxes bank_mail(.review_unread(f_unread),""")
soc=once(soc, 'module ppe_mailboxes(', """module ppe_mailboxes(
 output wire [15:0] review_unread,""")
soc=once(soc, '   reg [3:0] unread;', """   reg [3:0] unread;
   assign review_unread[4*r+:4]=unread;""")
soc=once(soc,'   reg [3:0] unread;', '''   reg [3:0] unread;
`ifdef GLUE
    reg f_valid=0;
    always @(posedge clk) begin
       f_valid<=1;
       if(f_valid) assert((unread & ~present)==0);
    end
`endif''')
p.Path('top.v').write_text(top)
p.Path('owned.v').write_text(soc)
# Rebind standalone contracts to the real instances. Former environment
# assumptions become obligations to prove in the assembled design.
def readcheck(name):
    path=h/'refs'/name if '/' not in name else h/name
    if not path.exists(): path=h/name
    txt=path.read_text().replace('assume(', 'assert(')
    assert 'assume(' not in txt
    return txt
def guard(flag,check):
    return '\n`ifdef '+flag+'\n'+check+'\n`endif\n'
def hook(file,flag,*names):
    src=p.Path(file)
    txt=src.read_text()
    txt=once(txt,'endmodule',guard(flag,'\n'.join(map(readcheck,names)))+'endmodule')
    src.write_text(txt)
p.Path('forward_properties.vh').write_text(guard('PPE_CHECK','\n'.join(map(readcheck,['engine.vh','word_crc.vh','forward_properties.vh']))))
hook('ppe_sample_filter.v','PPE_CHECK','filter.vh')
hook('stream.v','WIRE_CHECK','stream_checks.vh')
hook('mac.v','WIRE_CHECK','checksum.vh','tx.vh','rx.vh','tx_fcs.vh')
hook('router.v','WIRE_CHECK','router_check.vh')
# Non-driving observation ports for either arbitrary 32-bit memory word.
soc=once(soc, "4'hf : strb,ram);","4'hf : strb,ram,pidx,pview);")
soc=once(soc, "d,strb,buf0);","d,strb,buf0,sidx,sview);")
soc=once(soc, "d,strb,buf1);","d,strb,buf1,,);")
soc=once(soc, "output wire [31:0] q);","output wire [31:0] q, input wire [AW-1:0] watch, output wire [31:0] tap);")
soc=once(soc, " assign q=r;", " assign q=r; assign tap=words[watch];")
soc=once(soc,' wire [31:0] ram,buf0,buf1;', ''' (* anyconst *) reg [9:0] pidx;
 (* anyconst *) reg [8:0] sidx;
 wire [31:0] pview,sview;
 wire [31:0] ram,buf0,buf1;''')
soc=once(soc,anchor,anchor+guard('MEM_CHECK',readcheck('check.vh')))
p.Path('owned.v').write_text(soc)
# Do not enable the unrelated core testbench restrictions on reset or wait
# states. The RVFI wires expose retirement observations and do not drive DUT logic.
cpu=p.Path('picorv32.v')
rtl=cpu.read_text()
assert rtl.count('`ifdef FORMAL')==2
rtl=rtl.replace('`ifdef FORMAL','`ifdef OMIT_UPSTREAM_CHECKER')
# The same unrounded-address checks used in the standalone PDR proof now
# run at the instantiated CPU too. Prefix only the observer identifiers.
import re
transfer=readcheck('../cpu/transfer.vh')
transfer=re.sub(r'\bf_', 'link_f_', transfer)
cpu_checks=readcheck('invariants.vh')+'\n'+transfer
cpu.write_text(rtl.replace('endmodule',guard('CPU_CHECK',cpu_checks)+'endmodule',1))
# SPDX-License-Identifier: Apache-2.0
"""Read-only observations in a generated solver model. Independent capability spec."""
from pathlib import Path
import sys
expect = '1111'
def once(name,src,repl):
    p=Path(name)
    t=p.read_text()
    assert t.count(src)==1,(name,src)
    p.write_text(t.replace(src,repl))
once('ppe_engine.v','    output wire [15:0] publication','''    output wire review_cap, review_mode, review_ready,
    output wire [15:0] publication''')
once('ppe_engine.v','endmodule','''    assign review_cap = ENHANCED;
    assign review_mode = profile;
    assign review_ready = sealed && length==256 && base<128 && last<128;
endmodule''')
once('owned.v',' generate for(i=0;i<8;i=i+1) begin: engine',''' wire [3:0] r_cap,r_mode,r_ready;
 generate for(i=0;i<8;i=i+1) begin: engine''')
once('owned.v',' p(.group_start(launches[i])',''' p(.review_cap(r_cap[i]),.review_mode(r_mode[i]),.review_ready(r_ready[i]),.group_start(launches[i])''')
with Path('glue.vh').open('a') as out:
    out.write("""
localparam [3:0] required_mask=4'bMASK;
always @(posedge clk) assert(r_cap==required_mask);
generate for(genvar n=0;n<4;n=n+1) begin : check_profile
  wire request_mode = cmd_spec[n] && d[19:16]==14 && !active[n] && !fault[n];
  wire legal_mode = required_mask[n] && r_ready[n] && d[15:0]==16'hb601;
  always @(posedge clk) if(seen) begin
     if(!required_mask[n]) assert(!r_mode[n]);
     if($past(live && request_mode)) begin
        assert(fault[n] == !$past(legal_mode));
        if($past(legal_mode)) assert(r_mode[n] && !active[n]);
     end
  end
end endgenerate
""".replace('MASK',expect))
