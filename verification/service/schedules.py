#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check the integer schedules in the measured V10 peak and reserve series."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
from itertools import product
import json
from pathlib import Path
import re
import runpy
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SERVICE = runpy.run_path(str(HERE/'run.py'))
BUILD = SERVICE['BUILD']
START, replace, digest = (BUILD[k] for k in ('START','replace','digest'))
run = SERVICE['run']
PEER = ROOT/'verification/v10/performance/board.v'
RECORDS = [ROOT/'evidence/v10/performance'/k/'measurements.json' for k in ('full','matched')]


def read(path):
    return json.loads(path.read_text())


def plans():
    full, match = [read(file) for file in RECORDS]
    assert full['rtl'] == match['rtl'] == {p.name:digest(p) for p in (ROOT/'src').glob('*.v')}
    assert full['boot_sha256'] == match['boot_sha256']
    rows = []
    for profile, low in [('peak',5),('reserve',6)]:
        requests = [book['sets'][profile+str(i)] for book in (full,match) for i in range(4)]
        a,b = ([r[1] for group in items for r in group] for items in (requests[:4],requests[4:]))
        assert len(a) == 16 and a == b
        for n,req in enumerate(a):
            raw = bytes.fromhex(req)[::-1]
            assert len(raw) == 20 and raw[16] == 21 and raw[18]&15 == 0
            settings = [int.from_bytes(raw[i:i+4],'little') for i in range(0,16,4)]
            assert all(s&65535 == low+64 for s in settings)
            for offset,gap in product((0,1),repeat=2):
                leads = [((s>>16)&511)+offset for s in settings]
                last = max(leads)+32*(low+4)
                name = f'{profile}-{n:02d}-{offset}{gap}'
                rows.append(dict(name=name,profile=profile,request=req,low=low,
                                 settings=settings,offset=offset,gap=gap,leads=leads,
                                 cycles=last+43+gap,deselect=last+9))
    assert len(rows) == len({row['name'] for row in rows}) == 128
    # Force the fixture one clock late on lane 2 for the first schedule.
    rows.append(dict(rows[0],name='delay_control'))
    return rows


def choice(values):
    a,b,c,d = values
    return f'i==0 ? {a} : i==1 ? {b} : i==2 ? {c} : {d}'


def references(path):
    wrapper = replace(PEER.read_text(),"(L<2) ? rawaddr : (rawaddr & 7'h03)",'rawaddr')
    assert hashlib.sha256(wrapper.encode()).hexdigest() == read(RECORDS[0])['wrapper_sha256']
    # Use the exact lane. Extract only the active group-control states.
    # Fix the end of COMMIT to "continue" and exclude external watchdog resets.
    lane = wrapper[:wrapper.index('module board(')]
    state = wrapper[wrapper.index(' localparam LOCK='):wrapper.index(' reg [3:0] state=LOCK;')]
    controls = wrapper[wrapper.index('      START:begin'):wrapper.index('      COMMIT:begin')]
    board = lane + '''
module controller(input wire clk, input wire [20:0] seqno, input wire [3:0] done,
    output reg selected=0, output wire start,commit);
''' + state + '''
 reg [3:0] state=START;
 reg [16:0] n;
 wire [21:0] completed={1'b0,seqno};
 assign start=state==START;
 assign commit=state==COMMIT;
 always @(posedge clk) case(state)
''' + controls + '''
      COMMIT:state<=START;
      default:state<=LOCK;
 endcase
endmodule
'''
    (path/'bench.sv').write_text(board)
    (path/'table.hex').write_bytes((path/'reply.hex').read_bytes())


def prepare(path, plan):
    BUILD['make'](path, plan['profile'])
    cfg = read(path/'setup.json')
    references(path)
    q = (path/'quad.sv').read_text()
    # This is a closure step. The cold upload and the idle lemma use run.py.
    i = q.index(' reg [31:0] a,d;')
    j = q.index(' wire issue=a!=0')
    q = q[:i]+''' wire [31:0] a=0,d=0;
 reg [7:0] oracle [0:127];
 initial $readmemh("reply.hex",oracle);
''' + q[j:]
    last = START+plan['cycles']
    peers = (HERE/'peers.sv').read_text()
    for key in ('gap','offset'):
        peers = replace(peers,'@'+key.upper()+'@',str(plan[key]))
    old = f" localparam FINISH={cfg['finish']};"
    q = replace(q,old,'')
    q = replace(q,' wire [3:0] wrong, missing;',f''' wire [3:0] wrong, missing;
 localparam FINISH={last};
 reg schedule_error=0;
'''+peers)
    settings = list(plan['settings'])
    if plan['name'] == 'delay_control':
        settings[2] += 65536
    values = [f"32'h{s:08x}" for s in settings]
    lane = replace((HERE/'lane.sv').read_text(),'@RECIPE@',choice(values))
    q = replace(q,'   assign wrong[i]=fail;',lane+'   assign wrong[i]=fail;')
    q = replace(q,'LEAD=16;', 'LEAD='+choice(plan['leads'])+';')
    q = replace(q,'if(tick==LAST+6)',"if(tick==START+"+str(plan['deselect'])+")")
    q = replace(q,'samples!=8 || !select_n || sck || drive','samples!=8 || !select_n || sck || mosi || drive')
    q = replace(q,'&& !wrong && !missing);',
                '&& !wrong && !missing && overlap && !schedule_error && !bench_error && bench_start && !bench_selected);')
    (path/'quad.sv').write_text(q)
    # A quiet host keeps all four memories read-only. Map the constant tables.
    model = (path/'model.ys').read_text()
    model = replace(model,'-formal -sv quad.sv','-formal -sv bench.sv quad.sv')
    model = replace(model,'memory -nomap -nordff','memory -nordff')
    (path/'model.ys').write_text(model)
    fixture = {p:digest(path/p) for p in (*cfg['fixture'],'bench.sv','table.hex')}
    meta = dict(plan=plan,source=cfg['source'],contract=cfg['contract'],fixture=fixture)
    (path/'setup.json').write_text(json.dumps(meta,indent=2)+'\n')
    return meta


def simulate(path, plan):
    # Recheck one four-state example per case, with all four different data paths.
    s = (path/'quad.sv').read_text()
    s = replace(s, 'always @($global_clock) clk<=!clk;', 'always #5 clk=!clk;')
    for old, new in [('[7:0] watch','[7:0] watch=19'),
                     ('[27:0] addresses',"[27:0] addresses={7'd127,7'd64,7'd63,7'd0}"),
                     ('[18:0] other_bits',"[18:0] other_bits=19'h65ac3"),
                     ('[3:0] seed_msb',"[3:0] seed_msb=4'h9")]:
        s = replace(s, '(* anyconst *) reg '+old+';', 'wire '+new+';')
    s = replace(s, '(* anyseq *) reg [3:0] feedback;', 'wire [3:0] feedback=0;')
    s = replace(s, 'if(!drive || data!=(expected[7-b]^', 'if(drive!==1 || data!==(expected[7-b]^')
    s = replace(s, 'wire_sck!=sck || wire_mosi!=mosi','wire_sck!==sck || wire_mosi!==mosi')
    s = replace(s, 'sample!=(!select_n', 'sample!==(!select_n')
    old = s[s.index(' always @* begin\n   // Only query'):s.index('endmodule')]
    s = replace(s,old,''' always @(negedge clk) if(tick==FINISH) begin
    $display("OUT %d %b %b %b %b %b %b %b %b %b",tick,invariant,control_error,
          wrong,missing,overlap,schedule_error,bench_error,bench_start,bench_selected);
    $finish;
 end
''')
    (path/'replay.sv').write_text(s)
    run(path,'comp.log','iverilog','-g2012','-DPPE_PORTABLE_RAM','-s','quad',
        'ppe_sample_filter.v','ppe_engine.v','router.v','mac.v','stream.v','bench.sv','replay.sv','-o','sim.vvp')
    run(path,'sim.log','vvp','-N','sim.vvp')
    row, = (r for r in (path/'sim.log').read_text().splitlines() if r.startswith('OUT '))
    fields = row.split()
    assert int(fields[1]) == START+plan['cycles']
    assert fields[2:7] == ['1','0','0000','0000','1'], row
    if plan['name'] == 'delay_control':
        assert fields[7:] == ['1','1111','0','0'], row
    else:
        assert fields[7:] == ['0','0000','1','0'], row
    return fields[8]


def audit_model(text):
    # No assumptions. The RAM contents are constant here because there is no writer.
    assert not re.search(r'^\d+ (constraint |sort array )',text,re.M)
    assert len(re.findall(r'^\d+ bad ',text,re.M)) == 1
    for key,n in (('addresses',28),('other_bits',19),('writing',4),('image_ok',4)):
        (s,v), = re.findall(fr'^\d+ uext (\d+) (\d+) 0 {key} ;',text,re.M)
        assert f'\n{s} sort bitvec {n}\n' in text
        if n == 4:
            value = '0000' if key == 'writing' else '1111'
            assert f'\n{v} const {s} {value}\n' in text
        else:
            assert f'\n{v} state {s}\n' in text
            assert re.search(fr'^\d+ next {s} {v} {v}$', text, re.M)
            assert not re.search(fr'^\d+ init {s} {v} ', text, re.M)


def execute(out,plan,review):
    name = plan['name']
    path = out/name
    k = 2*plan['cycles']
    if not review:
        prepare(path,plan)
        run(path,'out.log','yosys','-Q','-ql','build.log','model.ys')
        run(path,'btor.log','btormc','-v','-kmin',str(k),'-kmax',str(k),'quad.btor')
    cfg = read(path/'setup.json')
    with tempfile.TemporaryDirectory() as tmp:
        dest = Path(tmp)/'rebuild'
        assert cfg == prepare(dest,plan)
        for f,h in cfg['fixture'].items():
            assert digest(path/f) == h
        run(dest,'out.log','yosys','-Q','-ql','build.log','model.ys')
        assert digest(path/'quad.btor') == digest(dest/'quad.btor')
    audit_model((path/'quad.btor').read_text())
    log = (path/'btor.log').read_text()
    assert '1 bad, 0 constraints' in log
    assert f'calling BMC on 1 properties from bound {k} up-to maximum bound k = {k}' in log
    assert f'checking forward frame bad state property 0 at bound k = {k}' in log
    if name == 'delay_control':
        assert f'bad state property 0 reachable at bound k = {k} SATISFIABLE' in log
        trace, = re.findall(r'^sat\nb0\n.*?^\.\n',log,re.M|re.S)
        assert f'\n#{k}\n' in trace and f'\n@{k}\n' in trace
        (path/'witness.btor').write_text(trace)
        run(path,'recheck.log','btorsim','-c','quad.btor','witness.btor')
        verdict = 'counterexample'
    else:
        assert f'bad state property 0 at bound k = {k} UNSATISFIABLE' in log
        assert '\nsat\n' not in log
        verdict = 'closed'
    replay = simulate(path,plan)
    print('PASS',name,k,verdict,replay,flush=True)
    return cfg, dict(**plan,bound=k,model=digest(path/'quad.btor'),verdict=verdict,
                     fixture=digest(path/'quad.sv'),example_mismatch=replay)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('output',type=Path)
    p.add_argument('--jobs',type=int,choices=range(1,7),default=2)
    p.add_argument('--review',action='store_true')
    args = p.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=args.review)
    program = plans()
    with ThreadPoolExecutor(args.jobs) as pool:
        records = list(pool.map(lambda plan:execute(out,plan,args.review),program))
    base = records[0][0]
    for cfg,_ in records:
        assert cfg['contract'] == base['contract'] and cfg['source'] == base['source']
        for k,v in cfg['fixture'].items():
            if k != 'quad.sv':
                assert base['fixture'][k] == v
    src = dict(base['source'])
    for item in (PEER, *RECORDS, HERE/'schedules.py', HERE/'run.py', HERE/'peers.sv', HERE/'lane.sv'):
        src[str(item.relative_to(ROOT))] = digest(item)
    versions = {}
    for cmd in (['yosys','-V'], ['btormc','--version'], ['iverilog','-V']):
        versions[cmd[0]] = subprocess.check_output(cmd,text=True,stderr=subprocess.STDOUT).splitlines()[0]
    summary = dict(source=src,versions=versions,contract=base['contract'],
                   common={k:v for k,v in base['fixture'].items() if k != 'quad.sv'},
                   cases=[record for _,record in records])
    (out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')


if __name__ == '__main__':
    if not __debug__:
        sys.exit('Enable assertions')
    main()
