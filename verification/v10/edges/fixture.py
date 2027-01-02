# SPDX-License-Identifier: Apache-2.0
"""Build formal fixture from the released wiring, plus a matching RV32I test."""
import binascii
import pathlib
import sys
src=pathlib.Path(sys.argv[1])/'src'
here=pathlib.Path(__file__).resolve().parent
owned=(src/'owned.v').read_text()
def part(first,stop):
    assert owned.count(first)==1 and owned.count(stop)==1, (first,stop)
    lo,hi=owned.index(first),owned.index(stop)
    assert lo<hi
    return owned[lo:hi]
def batch(end):
    return [
        [0xa3ac,0xa453,0xa108,end],                # write AC53 then FAIL / END
        [0x1003,0xa110,0xa108,0],                  # SNAP 0 one edge later, publish copy
        [0x1004,0xa110,0xa108,0],                  # SNAP 0 two edges later, publish copy
        [0x1003,0xa114,0x9104,0,0xa301,0xa108,0],  # FRESH 0 one edge later, publish if set
    ]
def seal(p):
    return binascii.crc_hqx(b''.join(x.to_bytes(2,'big') for x in p),0xffff)
def image(end):
    for i,p in enumerate(batch(end)):
        for x in [0x10000,*[0x20000|x for x in p],0xd0000|seal(p)]:
            yield 0x4080+4*i, x
    yield 0x4028,15
    yield 0x402c,1
case=[]
firmware=[]
for w,variant in enumerate((0xe000,0)):
    firmware.append(',\n'.join('{0x%x,0x%x}'%x for x in image(variant)))
for t,((a,f),(b,e)) in enumerate(zip(image(0xe000),image(0)),1):
    assert a==b
    case.append(f"    {t}: begin a=32'h{a:x}; d=fail_case ? 32'h{f:x} : 32'h{e:x}; end")
pathlib.Path('transactions.h').write_text('static const unsigned txns[2][%d][2]={\n{'%t+'},\n{'.join(firmware)+'}};\n')
prefix="""
// Command boundary at an established engine lease, no incoming pin transitions.
module witness(input wire clk);
localparam N=4;
reg [5:0] tick=0;
always @(posedge clk) if (tick<63) tick<=tick+1;
wire live=tick!=0, leased=1, quiet=0, stream_mode=0, deny=0, control=0, config_map=0;
wire [7:0] pads=0;
wire [15:0] inputs=0,pdata,pen;
wire [1:0] wide=0;
wire [7:0] wide_tx,wide_en;
genvar i;
reg [31:0] a,d;
(* anyconst *) reg fail_case;
always @* begin
    a=0; d=0;
    case(tick)
"""+'\n'.join(case)+"""
    endcase
end
wire issue=a!=0, io=a[31:8]==24'h40;
wire [3:0] strb=15;
wire [3:0] targets={a==32'h408c,a==32'h4088,a==32'h4084,a==32'h4080};
localparam FIRE_TICK="""+str(t)+""";
"""
suffix="""
// Sampled values at tick k reflect state committed by edge k-1.
always @(posedge clk) begin
    if (tick==FIRE_TICK) assert(launches==15 && member_ready==15);
    if (tick==FIRE_TICK+1) assert(active[3:0]==15 && armed==0);
    if (tick==FIRE_TICK+4) assert(mail_valid==1 && mail[15:0]==16'hac53);
    if (tick==FIRE_TICK+5) begin
        assert(fault[0]==fail_case && snapshot[1]);
        assert(reader_valid[1]==!fail_case && reader_fresh[3]==!fail_case &&
               reader_data[31:16]==(fail_case ? 16'h0 : 16'hac53));
    end
    if (tick==FIRE_TICK+6) begin
        assert(snapshot[2] && reader_valid[2]==!fail_case);
        assert(!fail_case || (!reader_fresh[2] && reader_data[47:32]==0));
    end
    if (tick==FIRE_TICK+10) begin
        assert(fault[3:0]==fail_case && done[3:1]==7 && !active);
        assert(mail_valid==(fail_case ? 6 : 15));
        assert(mail[63:48]==(fail_case ? 16'h0 : 16'h0100) && mail[31:16]==(fail_case ? 16'h0 : 16'hac53));
        assert(mail[47:32]==(fail_case ? 16'h0000 : 16'hac53));
    end
end
endmodule
"""
pathlib.Path('fixture.sv').write_text('`default_nettype none\n'+prefix+part(" wire [7:0] active,done"," wire [15:0] pdata")+
    part(" wire arm=", " reg [1:0] rejected,wide;")+
    part(" generate for(i=0;i<8;i=i+1) begin: engine", " wire [7:0] mux=")+
    suffix+owned[owned.index("module ppe_mailboxes"): ])
print('FIRE tick',t)
for file in ['ppe_engine.v','ppe_sample_filter.v']:
    pathlib.Path(file).write_bytes((src/file).read_bytes())
pathlib.Path('forward_properties.vh').touch()
