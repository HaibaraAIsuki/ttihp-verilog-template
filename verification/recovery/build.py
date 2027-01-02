# SPDX-License-Identifier: Apache-2.0
"""Reuse the command cut, removing all four peer calendars and the timer."""
import json
from pathlib import Path
import runpy

HERE = Path(__file__).resolve().parent
BASE = runpy.run_path(str(HERE.parent/'commands/build.py'))
ROOT, replace, digest = (BASE[key] for key in ('ROOT', 'replace', 'digest'))
FILES = ('ppe_sample_filter.v', 'ppe_engine.v', 'router.v', 'mac.v', 'stream.v')


def make(folder):
    meta = BASE['make'](folder, 5, None)
    p = folder/'ppe_engine.v'
    original = p.read_text()
    t = replace(original, 'input wire [7:0] watch,', '''input wire [7:0] watch,
    input wire cs0, cs1, cs2, input wire [3:0] idle_count,
    output wire closed,''')
    p.write_text(replace(t, 'endmodule', (HERE/'engine.vh').read_text()+'endmodule'))

    p = folder/'router.v'
    t = replace(p.read_text(), 'output wire boundary,', 'output wire boundary, fixed_map,')
    fixed = t[t.index('assign boundary = '):t.index('endmodule')]
    fixed = replace(fixed, 'assign boundary', 'assign fixed_map')
    fixed = replace(fixed, '(mapped == 0)', '(mapped[11:0] == 0)')
    fixed = replace(fixed, '(gate == 0)', '(gate[3:0] == 0)')
    p.write_text(replace(t, 'endmodule', fixed+'endmodule'))

    p = folder/'quad.sv'
    t = p.read_text()
    t = t[:t.index('// Four independent')] + t[t.index(' wire invariant ='):]
    t = t[:t.index(' reg control_error=')] + (HERE/'monitor.vh').read_text() + t[t.index('endmodule'):]
    t = replace(t, ' wire [11:0] pins;', ' (* anyseq *) reg [11:0] pins;')
    t = replace(t, f" reg [11:0] tick={meta['initial_tick']};", '')
    t = replace(t, ' always @(posedge clk) tick<=tick+1;', '')
    t = replace(t, 'live=tick>=2', "live=1'b1")
    t = replace(t, ' wire [7:0] dout,oe,remapped_uo;', ''' wire [7:0] dout,oe,remapped_uo;
 wire [3:0] closed;
 wire fixed_map;
 reg [3:0] cs0=15, cs1=15, cs2=15, cs3=15, cs4=15;
 reg [3:0] old_drive=0, old_data=0;
 reg [3:0] idle=0;''')
    t = replace(t, 'ports(.boundary(router_ok),', 'ports(.boundary(router_ok),.fixed_map(fixed_map),')
    t = replace(t, 'p(.xx(xx[i]),', '''p(.cs0(cs0[i]),.cs1(cs1[i]),.cs2(cs2[i]),
    .idle_count(idle),.closed(closed[i]),.xx(xx[i]),''')
    assert 'tick' not in t and 'packets' not in t and 'wire [31:0] a=0,d=0;' in t
    p.write_text(t)
    (folder/'model.ys').unlink()
    (folder/'setup.json').unlink()
    (folder/'run.sby').write_bytes((HERE/'run.sby').read_bytes())
    inputs = meta['source']
    for name in ('engine.vh', 'monitor.vh', 'run.sby', 'build.py'):
        inputs[str((HERE/name).relative_to(ROOT))] = digest(HERE/name)
    fixtures = {p.name: digest(p) for p in sorted(folder.iterdir())}
    assert set(fixtures) == {*FILES, 'words.hex', 'reply.hex', 'quad.sv', 'routes.hex', 'run.sby'}
    record = dict(source=inputs, fixture=fixtures, contract=meta['contract'])
    (folder/'setup.json').write_text(json.dumps(record, indent=2)+'\n')
    return record
