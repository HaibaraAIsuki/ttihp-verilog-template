# SPDX-License-Identifier: Apache-2.0
"""Reconstruct simultaneous SPI transactions and inspect the actual outputs in Icarus."""
from pathlib import Path
import re
import runpy

HERE = Path(__file__).resolve().parent
SERVICE = runpy.run_path(str(HERE.parent/'service/run.py'))
replace, run = SERVICE['replace'], SERVICE['run']


def pack(items):
    return sum((frame+(choice<<32)) << (35*i) for i,(choice,frame) in enumerate(items))


def replay(path, cfg, packets, expect_failure=False):
    raw = (path/'quad.sv').read_text()
    raw = replace(raw, 'always @($global_clock) clk<=!clk;', 'always #5 clk=!clk;')
    raw = replace(raw, '(* anyseq *) reg [3:0] feedback;', 'wire [3:0] feedback=0;')
    raw = replace(raw, '(* anyconst *) reg [7:0] watch;', "wire [7:0] watch=8'd19;")
    width = cfg.get('packet_bits',140)
    raw = replace(raw, f'(* anyconst *) reg [{width-1}:0] packets;',
                  f"wire [{width-1}:0] packets={width}'h{packets:0{width//4}x};")
    raw = replace(raw, 'if(!drive || data!=', 'if(drive!==1 || data!==')
    raw = replace(raw, 'reg fail=0;', '''reg fail=0,seen_failure=0;
   always @(posedge clk) begin
     if(fail && !seen_failure) begin
       $display("FAIL lane %d tick %d n %d op %h drive %b data %b sent %d samples %d",i,tick,n,op,drive,data,sent,samples);
       seen_failure<=1;
     end
   end
   always @(negedge clk) if(tick==FINISH)
     $display("LANE %d n %d frame %h initial %h X %h TX %h expected %h sent %d samples %d",
              i,n,frame,before_cmd,xx[i],tt[i],after_cmd,sent,samples);''')
    raw = replace(raw, '''always @* begin
   // Only query this assertion at 2*FINISH. The bound itself is checked.
   assert(tick==FINISH && !clk && invariant && !control_error && !wrong && !missing);''',
                  '''always @(negedge clk) if(tick==FINISH) begin
   $display("END %d %h %b %b %b %b %b %b",tick,packets,control_error,wrong,missing,invariant,at_boundary,image_ok);
   #1 $finish;''')
    finish = f"localparam FINISH={cfg['finish']};"
    raw = replace(raw,finish,'')
    raw = replace(raw,'module quad;', 'module quad; '+finish)
    (path/'replay.sv').write_text(raw)
    engine = (path/'ppe_engine.v').read_text()
    if cfg.get('mask') is None:
        engine = replace(engine, 'endmodule', 'initial begin x=PRELOAD; tx=PRELOAD; end\nendmodule')
    (path/'sim_engine.v').write_text(engine)
    run(path,'compile.log','iverilog','-g2012','-DPPE_PORTABLE_RAM','-s','quad','ppe_sample_filter.v',
        'sim_engine.v','router.v','mac.v','stream.v','replay.sv','-o','replay.vvp')
    run(path,'sim.log','vvp','-N','replay.vvp')
    rows = (path/'sim.log').read_text().splitlines()
    assert sum(s.startswith('LANE') for s in rows)==4
    row, = (s for s in rows if s.startswith('END '))
    _,tick,packet,ctrl,wrong,missing,boundary,at,rom=row.split()
    assert int(tick)==cfg['finish'] and int(packet,16)==packets
    assert ctrl=='0' and rom=='1111',row
    assert missing==('0100' if cfg.get('corrupt') else '0000'),row
    if cfg.get('corrupt'):
        assert expect_failure and wrong=='0000' and boundary=='1' and at=='1111',row
    elif cfg.get('strict'):
        assert expect_failure and boundary=='0' and at!='1111' and wrong=='0000',row
    else:
        assert boundary=='1' and at=='1111' and bool(int(wrong,2))==expect_failure,row
    return dict(packet=packet,wrong=wrong,missing=missing,ready=boundary,engine=at)


def witness(model, trace, cfg):
    width = cfg.get('packet_bits',140)
    if cfg.get('idle'):
        return 0
    # The only packet bus is a free, time-invariant, full-width input.
    (s,v), = re.findall(r'^\d+ uext (\d+) (\d+) 0 packets ;',model,re.M)
    assert f'\n{s} sort bitvec {width}\n' in model and f'\n{v} state {s}\n' in model
    assert re.search(fr'^\d+ next {s} {v} {v}$', model,re.M)
    assert not re.search(fr'^\d+ init {s} {v} ', model,re.M)
    if trace:
        idx=re.findall(r'^(\d+) state ',model,re.M).index(v)
        data, = re.findall(fr'^{idx} ([01]+) state{idx}#0$', trace,re.M)
        assert len(data)==width
        return int(data,2)
    if width==152:
        return sum((frame+(length<<32))<<(38*i) for i,(length,frame) in enumerate(
            [(32,0x03007fa5), (13,0x05a5bbcc), (8,0x06000000), (63,0x04000000)]))
    return pack([(7,0x030041a5), (3,0x05a5bbcc), (1,0x06000000), (1,0x04000000)])
