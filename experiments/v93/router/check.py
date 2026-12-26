# SPDX-License-Identifier: Apache-2.0
"""Cycle equivalence of both router modes. Run with a baseline and candidate router.v."""
import argparse
from pathlib import Path
from hashlib import sha256
import subprocess

p=argparse.ArgumentParser(description=__doc__)
p.add_argument("base",type=Path)
p.add_argument("test",type=Path)
p.add_argument("path",type=Path)
p.add_argument("--mutant",action="store_true",help="Use a wrong lane permutation for a sensitivity check")
a=p.parse_args()
dest=a.path.resolve()
dest.mkdir()
for src,name in ((a.base,'baseline'),(a.test,'candidate')):
    text=src.read_text()
    print(name,sha256(src.read_bytes()).hexdigest(),flush=True)
    text=text.replace("module ppe_router ",f"module {name} ")
    if name=='candidate' and a.mutant:
        assert text.count("<< data[5:4]")==1
        text=text.replace('<< data[5:4]','<< (data[5:4] ^ 2\'b01)')
    text=text.replace("output reg enabled,stream,guard,rejected", """output reg enabled,stream,guard,rejected,
 output wire [71:0] control_q,
 output wire [191:0] map_q""")
    # Expose the actual stored configuration. Invalid words are unconstrained.
    fold="{4'b0001 << so[3:2],4'b0001 << so[1:0]}" if name=="baseline" else "{out_bank[j],out_lane[j]}"
    text=text.replace(" assign logical_in[j]=",f""" assign map_q[j*12+:12]=written[j] ? {{ins[j],{fold}}} : 12'b0;
    assign logical_in[j]=""")
    text=text.replace('endmodule',' assign control_q={written,mask,od,mapped,gate};\nendmodule')
    assert text.count("assign map_q[")==1
    (dest/f"{name}.sv").write_text(text)
for extra in ('compare.sv','compare.sby'):
    (dest/extra).write_bytes(Path(__file__).with_name(extra).read_bytes())
tasks=['full','part'] if a.mutant else ['full','part','fullcov','partcov']
r=subprocess.run(['sby','-j','2','-f','compare.sby',*tasks],cwd=dest)
expected='FAIL' if a.mutant else 'PASS'
for task in tasks:
    actual=(dest/('compare_'+task)/'status').read_text().split()[0]
    if actual!=expected:
        raise SystemExit(f'{task}: expected {expected}, got {actual}')
    print(task,actual,'(expected)')
if r.returncode!=(2 if a.mutant else 0):
    raise SystemExit(f'Unexpected sby exit {r.returncode}')
