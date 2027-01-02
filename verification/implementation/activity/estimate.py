#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Use a checked zero-delay gate replay to annotate power at the extracted design."""
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'duty'))
import sweep
sys.path.insert(0,str(HERE.parents[1]/'propagation'))
import screen
sys.path.insert(0,str(HERE))
from accounting import GROUPS, per_instance, reconcile
from waveform import check_header


def generate(src,work,out,w,timed=None,stream_vcd=False):
    net,=src.glob('runs/wokwi/*-openroad-fillinsertion/*.nl.v')
    final,=src.glob('runs/wokwi/final/nl/*.nl.v')
    assert sweep.sha(net)==sweep.sha(final)
    assert sweep.sha(work/'vectors.hex')==w['vectors']
    active_net=net
    if timed:
        proof=json.loads((timed/'timed.json').read_bytes())
        active_net=timed.resolve()/'timed.v'
        assert proof['script']==sweep.sha(HERE/'delayed.py')
        assert sweep.sha(active_net)==proof['timed'] and proof['screen']['netlist']==sweep.sha(net)
        sdf,=(src/'runs/wokwi/final/sdf').glob('nom_'+proof['screen']['side']+'*/*.sdf')
        assert sweep.sha(sdf)==proof['screen']['sdf']
    n=w['samples']
    assert 0<w['first']<n and n-w['first']==w['active_cycles']
    if w.get('phase')=='launch':
        assert w['groups']==w['bytes']==0 and w['first']==8210
        assert w['samples']==w['fire']+1 and w['profile']=='peak'
    else:
        assert w['groups']==128 and w['bytes']==512
    shutil.copyfile(work/'vectors.hex',out/'vectors.hex')
    # Observe exactly the active frames. Retain the input and output checks
    # throughout the unmeasured boot and warm-up interval as well.
    bench=(screen.HERE/'replay.sv').read_text()
    marker='reg clk = 0;'
    assert bench.count(marker)==1
    start=w['first']*20000-1
    dump=f"""
    initial begin
        #{start};
        $dumpfile("activity.vcd");
        $dumpvars(2,chip);
    end"""
    (out/'bench.sv').write_text(bench.replace(marker,marker+dump))
    lib=sweep.PDK/'ihp-sg13cmos5l/libs.ref'
    cells=lib/'sg13cmos5l_stdcell/verilog'
    ram=lib/'sg13cmos5l_sram/verilog'
    models=[cells/('sg13cmos5l_'+s+'.v') for s in ('udp','stdcell')]
    models.extend(ram/f'RM_IHPSG13_1P_{t}_bm_bist.v' for t in
                  ('core_behavioral','256x16_c2','512x32_c2','1024x32_c2'))
    screen.run(out,'build',['iverilog','-g2012','-DGL_TEST','-DFUNCTIONAL','-DSIM','-s','pin_screen',
                            f'-Ppin_screen.N={n}',f'-Ppin_screen.EXPECT_RELEASES={w["releases"]}',
                            *models,active_net,'bench.sv','-o','a.vvp'])
    command=['vvp','-N','a.vvp','+HIGH=10000']
    if stream_vcd:
        from trace_stream import simulate
        raw_size=simulate(out,command,start,n*20000)
    else:
        screen.run(out,'simulation',command)
    log=(out/'simulation.log').read_text()
    assert 'Warning' not in log and 'Error' not in log
    values,=re.findall(screen.PATTERN,log)
    assert list(map(int,values[:4]))==[n,10000,0,w['releases']]
    dest=out/'activity.vcd.gz'
    if not stream_vcd:
        vcd=out/'activity.vcd'
        raw_size=vcd.stat().st_size
        with vcd.open('rb') as stream:
            # Remove only Icarus' host timestamp for a repeatable digest.
            assert stream.readline().strip()==b'$date'
            assert stream.readline().strip()
            assert stream.readline().strip()==b'$end'
            offset=stream.tell()
            check_header(stream)
            stream.seek(offset)
            with gzip.GzipFile(filename=str(dest),mode='wb',compresslevel=1,mtime=0) as z:
                shutil.copyfileobj(stream,z,1024*1024)
        times=[]
        with vcd.open('rb') as f:
            data=f.read(1024*1024)
            while data:
                times=re.findall(rb'(?:^|\n)#(\d+)\n',data)
                if times:
                    break
                data=data[-64:]+f.read(1024*1024)
                if len(data)<=64:
                    break
            assert times and int(times[0])==start
            f.seek(-128,2)
            assert f.read().splitlines()[-1]==('#'+str(n*20000)).encode()
        vcd.unlink()
    summary=dict(netlist=sweep.sha(net),vcd=sweep.sha(dest),bench=sweep.sha(out/'bench.sv'),
                 inputs={p.name:sweep.sha(p) for p in models},raw_bytes=raw_size,
                 first_ps=start,last_ps=n*20000,workload=w)
    if timed:
        summary['propagation']=proof
        summary['events']=dict(zip(screen.KEYS,map(int,values),strict=True))
    sweep.save(out/'stimulus.json',summary)
    print('PASS gate replay',w['mode'],w['profile'],n,flush=True)
    return summary


def parse(body):
    assert 'POWER FINISHED' in body and not re.search(r'(?:Error|Warning):',body)
    pins,=re.findall(r'Annotated (\d+) pin activities\.',body)
    vcd,=re.findall(r'^vcd\s+(\d+)',body,re.M)
    assert int(pins)>100000 and pins==vcd and re.findall(r'^unannotated\s+(\d+)',body,re.M)==['0']
    rows={}
    for group in GROUPS:
        records=re.findall('^'+group+r'\s+(\S+)\s+(\S+)\s+(\S+)\s+(\S+)\s+',body,re.M)
        assert len(records)==2
        rows[group]=[list(map(float,r)) for r in records]
    audit=per_instance(body)
    reconcile(rows,audit)
    return int(pins),rows,audit


def report(src,out,info,side,prefix,template):
    corner,=[c for c in sweep.CORNERS if c.startswith('nom_'+side+'_')]
    base=template/('50-'+corner)
    tcl=(base/'run.tcl').read_text().split('set sta_report_default_digits')[0]
    assert 'read_spef' in tcl and 'read_verilog' in tcl
    shutil.copy2(base/'clock.sdc',out/'clock.sdc')
    name=side+'.tcl'
    (out/name).write_text(tcl+'''
if {![check_setup -verbose]} {error "Incomplete STA inputs"}
report_power -digits 8
puts "INSTANCES [llength [get_cells *]]"
report_power -instances [get_cells *] -digits 9
puts "ENDINSTANCES"
read_vcd -scope pin_screen/chip /duty/activity.vcd.gz
report_activity_annotation
report_power -digits 8
puts "INSTANCES [llength [get_cells *]]"
report_power -instances [get_cells *] -digits 9
puts "ENDINSTANCES"
puts "POWER FINISHED"
''')
    cmd=['docker','run','--rm','--pull','never','--network','none','--read-only','--cap-drop','ALL',
         '--security-opt','no-new-privileges','--user',f'{os.getuid()}:{os.getgid()}','--cpus','1',
         '--memory','2200m','--memory-swap','2200m','-e','HOME=/tmp','--tmpfs','/tmp:rw,mode=1777,size=32m','-w','/tmp',
         '-v',f'{out}:/duty:ro','-v',f'{src}:{sweep.PROJECT}:ro','-v',f'{sweep.PDK}:{sweep.PDKMNT}:ro',
         sweep.REF['container'],'sta','-no_splash','-exit','/duty/'+name]
    screen.run(out,side,cmd)
    pins,power,audit=parse((out/(side+'.log')).read_text())
    w=info['workload']
    total=audit[1]['sum_W'][-1]
    row=dict(corner=corner,annotated=pins,unannotated=0,total_mW=total*1000,
             power_W=power,instance_sums=audit,
             tcl=sweep.sha(out/name),spef=prefix,clock=sweep.sha(out/'clock.sdc'),**info)
    if w.get('phase')=='launch':
        row['launch_nJ']=total*20*w['active_cycles']
        print('PASS launch',w['mode'],corner,pins,'pins',row['total_mW'],'mW',row['launch_nJ'],'nJ',flush=True)
        sweep.save(out/(side+'.json'),row)
        return
    row['nJ_per_byte']=total*20*w['active_cycles']/w['bytes']
    # Keep identical serialized schemas for the existing service archives.
    order=['corner','annotated','unannotated','total_mW','nJ_per_byte']
    row={k:row[k] for k in order} | row
    sweep.save(out/(side+'.json'),row)
    print('PASS',w['mode'],w['profile'],corner,pins,'pins',row['total_mW'],'mW',row['nJ_per_byte'],'nJ/byte',flush=True)


def main():
    if not __debug__:
        sys.exit('Enable assertions.')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('layout',type=Path)
    p.add_argument('workload',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('--side',action='append',choices=('fast','typ','slow'))
    p.add_argument('--timed',type=Path,help='compiled wrapper directory from delayed.py')
    p.add_argument('--stream-vcd',action='store_true',help='compress the Icarus trace through a FIFO during simulation')
    p.add_argument('--reuse',action='store_true',help='reuse a completed VCD for another corner')
    a=p.parse_args()
    src,work,out=(x.resolve() for x in (a.layout,a.workload,a.out))
    w=json.loads((work/'workload.json').read_text())
    assert src not in out.parents and out!=src and sweep.PDK not in out.parents
    out.mkdir(parents=True,exist_ok=a.reuse)
    if a.reuse:
        info=json.loads((out/'stimulus.json').read_text())
        assert w==info['workload'] and sweep.sha(work/'vectors.hex')==w['vectors']
        assert info['vcd']==sweep.sha(out/'activity.vcd.gz')
    else:
        info=generate(src,work,out,w,a.timed,a.stream_vcd)
    if 'propagation' in info:
        assert (a.side or ['typ'])==[info['propagation']['screen']['side']]
        assert a.timed and sweep.sha(a.timed/'timed.v')==info['propagation']['timed']
    else:
        assert not a.timed
    net,=src.glob('runs/wokwi/*-openroad-fillinsertion/*.nl.v')
    spef,=src.glob('runs/wokwi/*-openroad-rcx/nom/*.nom.spef')
    assert info['netlist']==sweep.sha(net)
    with tempfile.TemporaryDirectory() as tmp:
        template=Path(tmp)
        sweep.prepare(src,template,sweep.PDK)
        for side in (a.side or ['typ']):
            report(src,out,info,side,sweep.sha(spef),template)


if __name__=='__main__':
    main()
