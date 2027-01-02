# SPDX-License-Identifier: Apache-2.0
"""Decode solver choices and replay the reachable counterexamples on the original transitions."""
import json
from pathlib import Path
import re
import runpy
import subprocess

BASE = runpy.run_path(str(Path(__file__).resolve().with_name('build.py')))
replace = BASE['replace']
CS = 0x249


def decode(path):
    data = json.loads(path.read_bytes())
    assert data['format'] == 'Yosys Witness Trace' and not data['clocks']
    signals, steps = data['signals'], data['steps']
    assert len(steps) % 2 == 0
    assert [s for s in signals if not s['init_only']] == [
        dict(path=['\\pins'], offset=0, width=12, init_only=False)]
    assert signals[0]['path'] == ['\\pins']
    bits = steps[0]['bits'][::-1]
    initial = [{} for _ in range(4)]
    for s in signals:
        width = s['width']
        value, bits = bits[:width][::-1], bits[width:]
        assert len(value) == width and set(value) <= {'0','1'}
        if len(s['path']) != 2:
            continue
        scope, var = s['path']
        lane = re.fullmatch(r'\\engine\[([0-3])\]\.genblk1\.p', scope)
        if lane and var in ('\\x', '\\tx', '\\drive_value'):
            assert (s['offset'], width) == ((3,1) if var == '\\drive_value' else (0,8))
            initial[int(lane[1])][var[1:]] = int(value, 2)
    assert not bits
    for state in initial:
        assert {'x','tx'} <= set(state)
        state.setdefault('drive_value', 0)
    # Clk starts low. The transitions that sample the master are even to odd.
    assert all(re.fullmatch('[01]{12}', x['bits']) for x in steps[1:])
    pins = [int(x['bits'][-12:], 2) for x in steps[::2]]
    return dict(steps=len(steps), initial=initial, pins=pins)


def inspect(vector, values):
    n = len(vector['pins'])
    assert n*2 == vector['steps'] and len(values) == n+16
    assert len(vector['initial']) == 4
    assert all(set(x)=={'x','tx','drive_value'} and x['drive_value'] in (0,1) and
               0 <= x['x'] <= 255 and 0 <= x['tx'] <= 255 for x in vector['initial'])
    chip = [15]*5
    quiet = previous = last = 0
    for k, (pins, row) in enumerate(zip(vector['pins']+[CS]*16, values, strict=True)):
        assert 0 <= pins < 4096
        drive, data, ready = row
        assert 0 <= drive <= 15 and 0 <= data <= 15 and ready in (0,1)
        assert not (chip[-4] & drive)
        assert not (chip[-4] & chip[-5] & data)
        assert not (previous & ~drive & (last ^ data))
        if quiet >= 14 or k == 0:
            assert ready == 1 and drive == data == 0
        if k == n-1:
            hit = [drive==15 and chip[-3:]==[15]*3,
                   quiet==13 and not ready,
                   previous==15 and not drive and data==last==15]
            assert sum(hit) == 1, (hit, k, drive, data, previous, quiet, ready)
        previous, last = drive, data
        chip.append(sum(((pins >> (3*i)) & 1) << i for i in range(4)))
        quiet = quiet+1 if pins == CS else 0
    return ('three_cs', 'thirteen_idle', 'hold_high')[hit.index(True)]


def replay(folder, vector):
    s = (folder/'quad.sv').read_text()
    s = replace(s, 'always @($global_clock) clk<=!clk;', '')
    s = replace(s, '(* anyseq *) reg [3:0] feedback;', 'wire [3:0] feedback=0;')
    s = replace(s, '(* anyconst *) reg [7:0] watch;', "wire [7:0] watch=8'd19;")
    s = replace(s, '(* anyseq *) reg [11:0] pins;', 'reg [11:0] pins;')
    choices = []
    for i, state in enumerate(vector['initial']):
        choices.append(f"        {i}: begin p.x={state['x']}; p.tx={state['tx']}; "
                       f"p.drive_value[3]={state['drive_value']}; end")
    inject = '   initial begin\n     #1;\n     case(i)\n'+'\n'.join(choices)+'\n     endcase\n   end\n'
    s = replace(s, '   assign pdata[4*i+:4]', inject+'   assign pdata[4*i+:4]')
    samples = vector['pins'] + [CS]*16
    (folder/'samples.hex').write_text(''.join(f'{v:03x}\n' for v in samples))
    n = len(samples)
    monitor = f'''
 reg [11:0] stimulus[0:{n-1}];
 integer n;
 initial begin
    $readmemh("samples.hex",stimulus);
    #2;
    for (n=0;n<{n};n=n+1) begin
      pins=stimulus[n];
      #4;
      $display("OBS %h %h %b",oe,dout,invariant);
      clk=1;
      #5;
      clk=0;
      #1;
    end
    $finish;
 end
'''
    s = s.replace(' end\nendmodule\nmodule ppe_mailboxes', ' end\n'+monitor+'endmodule\nmodule ppe_mailboxes')
    assert s.count('OBS ') == 1
    s = re.sub(r'^ +cover\(.+$', '', s, flags=re.M)
    (folder/'replay.sv').write_text(s)
    result = subprocess.run(['iverilog','-g2012','-DPPE_PORTABLE_RAM','-s','quad','-o',
                             'check.vvp', *BASE['FILES'], 'replay.sv'], cwd=folder, check=True,
                            capture_output=True, text=True)
    out = subprocess.check_output(['vvp','-N','check.vvp'], cwd=folder, text=True)
    assert 'ERROR' not in result.stderr+out and 'FATAL' not in out, out[-500:]
    values = []
    for line in out.splitlines():
        if line.startswith('OBS '):
            _, drive, data, ready = line.split()
            assert drive[1:] == data[1:] == '0'
            values.append([int(drive[0],16), int(data[0],16), int(ready)])
    key = inspect(vector, values)
    (folder/f'{key}.log').write_text(out)
    return key, ''.join('%x%x%d' % tuple(v) for v in values)


def check(vector, encoded):
    assert re.fullmatch('([0-9a-f][0-9a-f][01])+', encoded)
    rows = [[int(x, 16) for x in encoded[i:i+3]] for i in range(0, len(encoded), 3)]
    return inspect(vector, rows)
