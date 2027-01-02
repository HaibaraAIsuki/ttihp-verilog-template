#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Prove entry to a READ boundary and closure of a whole group or one idle cycle."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy

HERE = Path(__file__).resolve().parent
QUAD = HERE.parent/'quad'
START = 24+1024+16+1+32
# One source of truth for both sides of the inductive cut.
ENGINE = dict(length=256, pc=3, base=0, last=98, fixed_window=1, running=1,
              fault=0, done=0, profile=1, sealed=1, stop_requested=0,
              link_valid=0, guard_en=0, tbl_op=0, open_drain=0,
              drive_enable=0, drive_value=0, tx_count=0, rx_count=0,
              first=9, synchronized=9, filter_enable=0, word_q="16'hd203")
ROUTER = dict(enabled=1, stream=0, guard=0, rejected=0, written=65535,
              od=0, mask="16'hf000", mapped=0, gate=0)
GROUP = dict(armed=0)
SOC = dict(rejected=0)
CASES = dict(cold=(5, False), idle=(5, False), peak=(5, False),
             reserve=(6, False), peak_skew=(5, True), reserve_skew=(6, True),
             lost_word=(5, False), short_tail=(5, False))


def replace(body, old, new):
    assert body.count(old) == 1, old
    return body.replace(old, new)


def cut(values, step, name):
    init = ''
    if step:
        init = 'initial begin\n' + ''.join(f'  {k} = {v};\n' for k,v in values.items()) + 'end\n'
    condition = ' &&\n  '.join(f'({k} == {v})' for k,v in values.items())
    return init + f'assign {name} = {condition};\n'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def make(output, case):
    low, skew = CASES[case]
    runpy.run_path(str(QUAD/'build.py'))['make'](output,low,skew,False,False)
    cfg = json.loads((output/'setup.json').read_text())
    step = case not in ('cold', 'lost_word')
    burst = step and case != 'idle'
    start = START if step else 0
    cycles = cfg['finish']-START if burst else (1 if step else START)
    if case == 'short_tail':
        # Deliberately start the next group before the idle state is restored.
        cycles -= 12
    finish = start+cycles
    assert finish < 4096
    words = [int(s,16) for s in (output/'words.hex').read_text().split()]
    routes = [int(s,16) for s in (output/'routes.hex').read_text().split()]
    assert len(words) == 256 and len(routes) == 16 and words[3] == 0xd203
    router = dict(ROUTER)
    for i,v in enumerate(routes):
        router[f'ins[{i}]'] = v & 15
        router[f'outs[{i}]'] = (v>>4) & 15
    # Add observers to the production modules. No transition of a DUT
    # register is changed, except in the deliberate lost_word mutation.
    p = output/'ppe_engine.v'
    e = replace(p.read_text(), 'input wire clk,', '''input wire [7:0] watch,
    output wire boundary, content_ok, writing,
    input wire clk,''')
    probe = cut(ENGINE, step, 'boundary')
    probe += '''
    reg [15:0] image [0:255];
    initial $readmemh("words.hex",image);
    assign content_ok = memory[watch] == image[watch];
    assign writing = memory_enable && append_ok;
'''
    if step:
        probe += '    initial $readmemh("words.hex",memory);\n'
    if case == 'lost_word':
        e = replace(e, 'memory[memory_addr] <= arg;',
                    "memory[memory_addr] <= arg ^ (memory_addr==8'd19 ? 16'h1 : 16'h0);")
    p.write_text(replace(e, 'endmodule', probe+'endmodule'))
    p = output/'router.v'
    r = replace(p.read_text(), 'input wire clk,live,', 'output wire boundary, input wire clk,live,')
    p.write_text(replace(r, 'endmodule', cut(router,step,'boundary')+'endmodule'))
    p = output/'quad.sv'
    q = replace(p.read_text(),'reg [11:0] tick=0;',f'''reg [11:0] tick={start};
 (* anyconst *) reg [7:0] watch;
 wire [3:0] at_boundary, image_ok, writing;
 wire router_ok, group_ok, soc_ok;''')
    q = replace(q,'p(.group_start(launches[i])','''p(.boundary(at_boundary[i]),
    .content_ok(image_ok[i]),.watch(watch),.writing(writing[i]),.group_start(launches[i])''')
    q = replace(q,'ports(\n   .clk','ports(.boundary(router_ok),\n   .clk')
    q = replace(q,'group(.clk','group(.boundary(group_ok),.clk')
    q = replace(q,'module group_control(', 'module group_control(output wire boundary,')
    q = replace(q,' wire valid_arm =',cut(GROUP,step,'boundary')+' wire valid_arm =')
    q = replace(q,' reg [1:0] rejected,wide;',
                ' reg [1:0] rejected,wide;\n'+cut(SOC,step,'soc_ok'))
    if not burst:
        q = replace(q, 'if(tick==START) begin', "if(1'b0) begin")
        q = replace(q, 'samples!=8', 'samples!=0')
    q = replace(q, 'reg control_error=0;', '''wire invariant = (&at_boundary) && (&image_ok) &&
         router_ok && group_ok && soc_ok && dout==0 && remapped_uo==0 && oe==0;
 reg control_error=0;''')
    q = replace(q,'if(tick>=3 && (fault', '''if(tick==START && !invariant) control_error<=1;
   if(tick>=START && writing!=0) control_error<=1;
   if(tick>=3 && (fault''')
    q = replace(q, "localparam FINISH=START+"+str(cfg['finish']-START)+";",
                f'localparam FINISH={finish};')
    q = replace(q,'tick==FINISH && !control_error', 'tick==FINISH && !clk && invariant && !control_error')
    p.write_text(q)
    cfg['source']['verification/service/build.py'] = digest(HERE/'build.py')
    contract = dict(engine=ENGINE,router=router,group=GROUP,soc=SOC,image=digest(output/'words.hex'))
    cfg.update(case=case,step=step,burst=burst,initial_tick=start,cycles=cycles,
               half_step=2*cycles,finish=finish,contract=contract,
               fixture={k:digest(output/k) for k in cfg['fixture']})
    (output/'setup.json').write_text(json.dumps(cfg,indent=2)+'\n')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions')
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('output',type=Path)
    p.add_argument('case',choices=CASES)
    a = p.parse_args()
    make(a.output,a.case)
