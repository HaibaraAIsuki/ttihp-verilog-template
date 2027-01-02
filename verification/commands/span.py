# SPDX-License-Identifier: Apache-2.0
"""Extend the command cut to all prefix lengths, absent peers and an idle edge."""
import json
from pathlib import Path
import runpy

HERE = Path(__file__).resolve().parent
BUILD = runpy.run_path(str(HERE/'build.py'))
ROOT, replace, digest = (BUILD[k] for k in ('ROOT','replace','digest'))


def make(path, low, idle=False, corrupt=False):
    cfg = BUILD['make'](path,low,None)
    q = path/'quad.sv'
    t = q.read_text()
    t = replace(t, 'reg [139:0] packets;', 'reg [151:0] packets;')
    start, stop = t.index('   wire [31:0] frame='), t.index('   wire [11:0] last=')
    t = t[:start]+'''   wire [31:0] frame=packets[38*i+:32];
   wire [5:0] choice=packets[38*i+32+:6];
   wire engage=choice<=32;
   wire [5:0] n=engage ? choice : 0;
'''+t[stop:]
    t = replace(t, 'wire selected=tick>START', 'wire selected=engage && tick>START')
    t = replace(t, 'tt[i]!=after_cmd;', 'tt[i]!=(engage ? after_cmd : preloaded);')
    if idle:
        # The next boundary is at the very next low clock phase, so a
        # quiescent gap of any integer number of whole clocks can compose.
        old=cfg['finish']
        cfg.update(cycles=1,half_step=2,finish=cfg['initial_tick']+1,burst=False)
        t = replace(t, f'FINISH={old};', "FINISH="+str(cfg['finish'])+";")
        t = replace(t, 'wire engage=choice<=32;', "wire engage=1'b0;")
    if corrupt:
        # A 13-bit aborted write-disable is not an eight-bit command.
        t = replace(t, '(n==8 && op==4)', '((n==8 || (n==13 && i==2)) && op==4)')
    q.write_text(t)
    cfg['contract']['status'] += ', absent lanes retain both bytes'
    cfg.update(packet_bits=152,idle=idle,corrupt=corrupt)
    cfg['source'][str((HERE/'span.py').relative_to(ROOT))] = digest(HERE/'span.py')
    cfg['fixture']['quad.sv'] = digest(q)
    (path/'setup.json').write_text(json.dumps(cfg,indent=2)+'\n')
    return cfg
