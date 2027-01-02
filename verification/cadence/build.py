# SPDX-License-Identifier: Apache-2.0
"""At 5 MHz allow every lane to choose each rising edge one tick apart."""
import json
from pathlib import Path
import runpy

HERE = Path(__file__).resolve().parent
SPAN = runpy.run_path(str(HERE.parent/'commands/span.py'))
ROOT, replace, digest = (SPAN[k] for k in ('ROOT', 'replace', 'digest'))


def make(path, early=False):
    cfg = SPAN['make'](path, 6)
    q = path/'quad.sv'
    s = q.read_text()
    s = replace(s, 'reg [151:0] packets;', 'reg [279:0] packets;')
    s = replace(s, 'localparam LOW=6, HIGH=4, PERIOD=LOW+HIGH,', 'localparam PERIOD=10,')
    s = replace(s, 'localparam EARLY=LOW==6 ? 1 : 0;', '''// A separate constant for each of the 32 clock periods.
   wire [31:0] late=packets[152+i*32+:32];''')
    s = replace(s, '''   reg internal_sck=0;
   reg [4:0] remaining=LEAD+LOW-1;''', '''   reg [3:0] phase=0;
   wire [3:0] low_len=4'd5+late[index[4:0]];
   wire internal_sck=tick>ORIGIN && phase>=low_len;''')
    # phase 0..9 is independent of command, prefix and all 128 rising edges.
    # The pin is high from phase 5 or 6 through 9. The observer below
    # computes expected sample times separately, including an early check
    # on every 6/4 bit and a late check on every bit.
    a, b = s.index('     if(tick>START && index<n)'), s.index('     old_oe<=')
    s = s[:a]+'''     if(tick>ORIGIN && index<32) begin
       if(phase==9) begin
         phase<=0;
         index<=index+1'b1;
       end else phase<=phase+1'b1;
       if(index<n) begin
         if(!selected || tick!=ORIGIN+index*PERIOD+phase+1) fail<=1;
         if(sck!=(tick>ORIGIN+index*PERIOD+5+late[index[4:0]])) fail<=1;
         if(phase+1==low_len) sent<=sent+1'b1;
       end
     end
'''+s[b:]
    s = replace(s, 'sck || remaining!=0', 'sck || phase+1!=low_len')
    for name, offset in [('STATUS', 8), ('READ', 24)]:
        first = f'{name}+b*PERIOD+'
        edge = first+f'5+late[{offset}+b]'
        s = replace(s, 'tick=='+first+'LOW', 'tick=='+edge)
        s = replace(s, 'tick<='+first+'LOW+1', 'tick<='+edge+'+1')
        # Deliberately demand one extra sample only on lane 2, first
        # READ response bit and a 5/5 slot. No change to pins or DUT.
        margin = "-(i==2 && b==0 && !late[24])" if early and offset==24 else ''
        s = replace(s, 'tick>='+first+'LOW-EARLY', 'tick>='+first+'5'+margin)
    assert 'LOW' not in s and 'EARLY' not in s and 'remaining' not in s
    assert cfg['half_step']==712
    q.write_text(s)
    cfg.update(packet_bits=280, edge_choices=128, early=early)
    cfg['source'][str(Path(__file__).resolve().relative_to(ROOT))] = digest(Path(__file__))
    cfg['fixture']['quad.sv'] = digest(q)
    (path/'setup.json').write_text(json.dumps(cfg,indent=2)+'\n')
    return cfg
