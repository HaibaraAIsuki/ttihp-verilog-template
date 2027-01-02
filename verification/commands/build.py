# SPDX-License-Identifier: Apache-2.0
"""Add a complete-command and latch contract at the service proof boundary."""
from pathlib import Path
import json
import runpy

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BASE = runpy.run_path(str(HERE.parent/'service/build.py'))
replace, digest, START = [BASE[k] for k in ('replace','digest','START')]


def make(path,low,mask,hold=6,release=6,mutate=False,strict=False):
    assert low in (5,6) and (mask is None or 0 <= mask < 16)
    BASE['make'](path,'peak' if low==5 else 'reserve')
    cfg = json.loads((path/'setup.json').read_text())
    assert cfg['step'] and cfg['initial_tick']==START and cfg['burst']
    assert cfg['finish'] == START+16+32*(low+4)+20
    assert 1 <= hold <= 8
    p = path/'ppe_engine.v'
    e = replace(p.read_text(),'parameter ENHANCED=1','parameter ENHANCED=1, parameter PRELOAD=0')
    e = replace(e,'input wire [7:0] watch,','output wire [7:0] xx,tt, input wire [7:0] watch,')
    e = replace(e,'endmodule','''assign xx=x;
assign tt=tx;
initial begin x=PRELOAD; tx=PRELOAD; end
endmodule''')
    # An abort can leave an internal high data bit stored while OE is low.
    # Include either bit value on *entry and exit*. The physical pin must
    # still hold through release and be zero in the idle boundary.
    if not strict:
        e = replace(e,'  drive_value = 0;', "  drive_value = 4'bx000;")
        e = replace(e,'(drive_value == 0)','(drive_value[2:0] == 0)')
    if mask is None:
        # Leave both status registers independent and entirely unconstrained.
        e = replace(e, 'initial begin x=PRELOAD; tx=PRELOAD; end', '')
    p.write_text(e)
    p = path/'quad.sv'
    q = p.read_text()
    i,j = q.index(' reg [31:0] a,d;'),q.index(' wire issue=a!=0')
    q = q[:i] + f''' wire [31:0] a=0,d=0;
 localparam [3:0] PRE=4'h{(mask if mask is not None else 6):x};
 wire [7:0] xx[0:3],tt[0:3];
 reg [7:0] oracle [0:127];
 initial $readmemh("reply.hex",oracle);
''' + q[j:]
    q = replace(q,"#(.ENHANCED(1'b1)) p(.boundary",
                "#(.ENHANCED(1'b1),.PRELOAD(PRE[i]?2:0)) p(.xx(xx[i]),.tt(tt[i]),.boundary")
    peer = (HERE/'peer.sv').read_text()
    if mask is None:
        # The READ command and the latch updates do not require that the
        # two old bytes match. The first status response uses preloaded TX.
        peer = replace(peer,"wire [7:0] before_cmd={6'd0,PRE[i],1'b0};",
                       "reg [7:0] before_cmd,preloaded;")
        peer = replace(peer,'is_status ? before_cmd : oracle','is_status ? preloaded : oracle')
        peer = replace(peer,'if(tick==START && (xx[i]!=before_cmd || tt[i]!=before_cmd)) fail<=1;',
                       'if(tick==START) begin before_cmd<=xx[i];preloaded<=tt[i];end')
    for name,value in dict(LOW=low,HOLD=hold,RELEASE=release,
                           MUTATE='i==3 && is_status && b==6' if mutate else "1'b0").items():
        peer = replace(peer,f'@{name}@',str(value))
    q = q[:q.index(' // Model a synchronous')] + peer + q[q.index(' wire invariant ='):]
    p.write_text(q)
    p = path/'model.ys'
    p.write_text(replace(p.read_text(),'memory -nomap -nordff','memory -nordff'))
    # These extra conditions refer to the service cut, not a requirement
    # that every transfer return an all-zero X or TX byte.
    if not strict:
        del cfg['contract']['engine']['drive_value']
        cfg['contract']['engine']['drive_value[2:0]'] = 0
    cfg['contract']['status'] = ('initial x and tx free, status from tx, final x and tx from x and command'
        if mask is None else 'x==tx==2*wel on entry, one latch bit per lane')
    cfg.update(mask=mask,hold=hold,release=release,mutate=bool(mutate),strict=bool(strict))
    for src in [HERE/'build.py',HERE/'peer.sv']:
        cfg['source'][str(src.relative_to(ROOT))] = digest(src)
    cfg['fixture'] = {k:digest(path/k) for k in cfg['fixture']}
    (path/'setup.json').write_text(json.dumps(cfg,indent=2)+'\n')
    return cfg


def cold(path):
    BASE['make'](path,'cold')
    cfg = json.loads((path/'setup.json').read_text())
    p = path/'ppe_engine.v'
    # The engine is still free at time zero. Check the actual idle *after*
    # the startup LDX and TX have executed, including the two shift bytes.
    p.write_text(replace(p.read_text(),'assign boundary =', "assign boundary = (x==0) && (tx==0) &&"))
    cfg['contract']['status'] = 'x==tx==0 on all four lanes'
    cfg['source']['verification/commands/build.py'] = digest(HERE/'build.py')
    cfg['fixture'] = {k:digest(path/k) for k in cfg['fixture']}
    (path/'setup.json').write_text(json.dumps(cfg,indent=2)+'\n')
    return cfg
