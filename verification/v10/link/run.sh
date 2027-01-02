#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
unset ABC
export PATH="$HOME/opt/oss-cad-suite/bin:$PATH"
here=$(cd "$(dirname "$0")" && pwd)
src=$(realpath "$1")
mkdir -p "$2"; cd "$2"
python3 -IB "$here/../top/prepare.py" "$src"
python3 -IB - "$here" <<'PY'
from pathlib import Path
import sys
f=Path('owned.v')
s=f.read_text()
def edit(a,b):
    global s
    assert s.count(a)==1,a
    s=s.replace(a,b)
edit(' .mem_ready(ack[i]),',' .mem_instr(is_fetch[i]),.mem_ready(ack[i]),')
edit(' wire [1:0] valid,trap;', ' wire [1:0] is_fetch; wire [1:0] valid,trap;')
edit(' assign uo={go,loaded[10],bad,|trap,|fault,|active,finished};', ' assign uo={go,loaded[10],bad,|trap,|fault,|active,finished};\n'+(Path(sys.argv[1])/'link.vh').read_text())
f.write_text(s)
f=Path('top.sby')
f.write_text(f.read_text().replace('-DGLUE -DBOOT -DPPE_CHECK -DWIRE_CHECK -DMEM_CHECK','-DBOOT -DMEM_CHECK').replace('chip: depth 12','chip: depth 14'))
PY
sby -f top.sby chip >link.log 2>&1 || { tail -25 link.log; exit 1; }
grep -E 'DONE|successful proof' link.log
