# SPDX-License-Identifier: Apache-2.0
"""Check the V9.3 request predecoder against the V9.2 issue-time decode.

Run from a source checkout with Python 3.10+, SBY, Yosys and Boolector.
The unit uses the actual PicoRV32, one CPU, four PPEs and an initial reset.
Read data and peripheral state are independent symbolic inputs. Use --stalls
to replace the registered ack with arbitrary ready for tag alignment checks.
"""
import argparse
import hashlib
from pathlib import Path
import re
import subprocess

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--owned", type=Path, default=Path("src/owned.v"))
parser.add_argument("--cpu", type=Path, default=Path("src/picorv32.v"))
parser.add_argument("--out", type=Path, default=Path("v9/build/mmio"))
parser.add_argument("--stalls", action="store_true", help="check tag alignment with arbitrary ready")
parser.add_argument("--mutate", action="store_true", help="expect a counterexample for an invalid-lane alias")
args = parser.parse_args()
if not __debug__:
    raise RuntimeError("Run with assertions enabled")
source = args.owned.read_text()
cpu = args.cpu.read_bytes()
for path in (args.owned, args.cpu):
    print(hashlib.sha256(path.read_bytes()).hexdigest(), path, flush=True)


def section(first, stop):
    assert source.count(first) == 1, first
    begin = source.index(first)
    return source[begin:source.index(stop, begin)]


def replace(s, old, new):
    assert s.count(old) == 1, old
    return s.replace(old, new)


# Cut at the wrapper's memory and peripheral inputs. Preserve the processor
# instance, tags, bus selection, command qualifiers and launch controller.
unit = """`default_nettype none
module unit(input wire clk,live,stream_mode,quiet,leased,deny,ready,
            input wire [31:0] result, input wire [3:0] member_ready,
            input wire [7:0] active,fault, input wire config_locked,bad_rate);
 localparam CPUS=1, N=4;
"""
core = section(" wire [1:0] valid,trap;", " reg [1:0] finished;")
core = replace(core, " wire [31:0] result;", "")
core = replace(core, " reg last;", " wire last=1'b0;")  # second CPU is absent
if args.stalls:
    core = replace(core, " reg [1:0] ack;", " wire [1:0] ack={1'b0,ready};")
else:
    ack = section("   ack<=issue ?", "\n")
    assert "ack<=0;" in source
    core += " always @(posedge clk) if(!live) ack<=0; else " + ack + "\n"
if args.mutate:
    core = replace(core, "la_addr==32'h4080+4*k", "(la_addr & 32'hffffffef)==32'h4080+4*k")
unit += core
unit += section(" wire config_map=", " reg [1:0] rate;")
unit += section(" wire set_poly=", " wire config_locked=")
unit += replace(section(" wire owner =", " // V9.1."), " wire [3:0] member_ready;", "")
unit += section(" wire invalidating_cmd=", " ppe_mailboxes bank_mail")
unit += section(" reg [1:0] rejected,wide;", " generate for(i=0;i<8;i=i+1) begin: engine")
cmd_valid, = re.findall(r"\.cmd_valid\(([^)]+)\)", source)
assert ".cmd(d[19:16]),.arg(d[15:0])" in source
assert ".clear(clear_mail)" in source and ".group_start(launches[i])" in source
unit += """
 wire store=issue && (&strb);
 wire old_arm=store && a==32'h4028;
 wire old_fire=store && a==32'h402c;
 wire old_cmd=store && io && a[7:5]==4 && lane<N && owner && !stream_mode && !quiet;
 wire [3:0] old_addressed=old_cmd ? (4'b1 << lane[1:0]) : 0;
 wire [3:0] old_launches,old_armed;
 wire old_error;
 group_control reference(.clk(clk),.live(live),.available(leased && !quiet && !stream_mode && !deny),
    .cancel(control || config_map),.addressed(old_addressed),.ready(member_ready),
    .arm(old_arm),.fire(old_fire),.data(d),.launch(old_launches),.armed(old_armed),.error(old_error));
 wire [3:0] old_clear=old_launches | fault[3:0] | (old_addressed & {4{invalidating_cmd}});
 wire reject_set=old_error || (issue && io && (a[7:5]==4 || a[7:5]==2) && lane>=N) ||
                 (store && io && a[7:5]==4 && (stream_mode || quiet)) ||
                 (rate_set && (config_locked || bad_rate)) ||
                 ((set_poly || set_residue) && config_locked) ||
                 (change && (leased || quiet || |active));
 wire reject_next=live && (reject_set || (rejected[0] && !(store && a==32'h4010)));
 reg seen=0;
 always @(posedge clk) begin
   seen<=1;
   if(!seen) assume(!live);
   if(seen) begin
     assert(!pick1);
     assert(arm==old_arm && fire==old_fire);
     assert(addressed==old_addressed);
     assert(armed==old_armed && launches==old_launches && group_error==old_error);
     assert(clear_mail==old_clear);
     assert(rejected[0]==$past(reject_next));
     if(valid[0]) assert(addr[0][1:0]==0);
"""
if not args.stalls:
    unit += """     assert(ack=={1'b0,$past(issue)});
     assert(!issue || !$past(issue));
"""
if "arm_hit" in core:
    unit += """     if(valid[0]) begin
       assert(arm_hit[0]==(addr[0]==32'h4028 && (&be[0])));
       assert(fire_hit[0]==(addr[0]==32'h402c && (&be[0])));
     end
"""
unit += """     cover(arm && !group_error);
     cover(fire && group_error);
     cover(|launches);
     cover(|(armed & addressed));
     cover(store && a==32'h4090);
     cover(issue && a==32'h4080 && strb==4'b0011);
     cover(issue && a==32'h4080 && strb==0);
     cover(live && trap[0]);
     cover(store && a==32'h4088 && quiet);
     cover(store && a==32'h4088 && stream_mode);
     cover(!live && $past(addressed[0]));
     cover(addressed[3] && invalidating_cmd && clear_mail[3]);
"""
if args.stalls:
    unit += "     cover(issue && trap[0]);\n     cover(addressed[2] && $past(addressed[2]) && $past(addressed[2],2));\n"
unit += """   end
 end
 generate for(i=0;i<N;i=i+1) begin: check_lane
   always @(posedge clk) if(seen) begin
     assert((""" + cmd_valid + """)==old_addressed[i]);
     cover(addressed[i]);
"""
if "command_hit" in core:
    unit += """     if(valid[0]) assert(command_hit[0][i]==(addr[0]==32'h4080+4*i && (&be[0])));
"""
unit += """   end
 end endgenerate
endmodule
""" + section("module group_control(", "module bank #")
config = """[tasks]
prove
cover
negative

[options]
prove: mode prove
prove: depth 5
cover: mode cover
cover: depth 24
negative: mode bmc
negative: depth 15
negative: expect fail

[engines]
smtbmc boolector

[script]
read_verilog -sv picorv32.v
read_verilog -formal -sv unit.sv
prep -top unit

[files]
picorv32.v
unit.sv
"""
# The CPU is read without FORMAL so its optional environment restrictions
# (maximum stall, single reset) do not restrict this proof.
args.out.mkdir(parents=True, exist_ok=True)
(args.out / "picorv32.v").write_bytes(cpu)
(args.out / "unit.sv").write_text(unit)
(args.out / "unit.sby").write_text(config)
tasks = ["negative"] if args.mutate else ["prove", "cover"]
subprocess.run(["sby", "-f", "unit.sby", *tasks], cwd=args.out, check=True)
if args.mutate:
    failure = (args.out / "unit_negative/FAIL").read_text()
    assert "assert" in failure and "trace" in failure
    print("PASS negative control rejected address alias")
