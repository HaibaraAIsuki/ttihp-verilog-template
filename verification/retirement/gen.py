#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Prepare the PicoRV32 command boundary proof and architectural checks."""
from pathlib import Path as P
import sys,shutil
base=P(__file__).resolve().parent
src=P(sys.argv[1])
out=P(sys.argv[2])
out.mkdir()
text=(src/'src/picorv32.v').read_text()
assert text.count('`ifdef FORMAL')==2 and '.ENABLE_COUNTERS(0),.ENABLE_COUNTERS64(0)) cpu(' in (src/'src/owned.v').read_text()
text=text.replace('`ifdef FORMAL','`ifdef OMIT_UPSTREAM_CHECKER')
(out/'cpu.v').write_text(text.replace('endmodule','`ifdef EFFECT\n`include "effect_check.vh"\n`else\n`include "observe.vh"\n`endif\nendmodule',1))
for f in base.iterdir():
    if f.suffix in ('.vh','.sby'):shutil.copy(f,out)
sys.path.insert(0,str(base))
from contract import build
build(src,out)
# Reuse the opcode and branch coverage manifest from the boot-based proof.
import subprocess,tempfile
with tempfile.TemporaryDirectory() as tmp:
    subprocess.run([sys.executable,'-IB',src/'verification/v10/cpu/generate.py',src],cwd=tmp,check=True)
    goals=(P(tmp)/'goals.vh').read_text()
assert goals.count('target && live && !completed')==51
goals=goals.replace('target && live && !completed','commit && !got_retire && !bad_alignment && !misdirect').replace('observed!=old','content!=old')
for name,kind,funct in [('LH','load',1),('LW','load',2),('LHU','load',5),('SH','store',1),('SW','store',2)]:
    goals+=f'    TRAP_{name}: cover(commit && !got_retire && bad_alignment && is_{kind} && f=={funct});\n'
for label,cond in [('JAL', 'is_j'),('JALR', "opc==7'h67")]:
    goals+=f'    TRAP_{label}: cover(commit && !got_retire && misdirect && ({cond}) && dst==watch && dst && old!=pc+4);\n'
for label,funct in [('BEQ',0),('BNE',1),('BLT',4),('BGE',5),('BLTU',6),('BGEU',7)]:
    goals+=f'    TRAP_{label}: cover(commit && !got_retire && misdirect && is_branch && f=={funct});\n'
assert goals.count('cover(')==64
(out/'goals.vh').write_text(goals)
