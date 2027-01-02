#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Static voltage-drop screen using checked, workload-specific cell powers."""
import argparse
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import re
import runpy
import struct
import subprocess
import sys

HERE=Path(__file__).resolve().parent
ACCOUNT=runpy.run_path(str(HERE/'accounting.py'))
DUTY=HERE.parent/'duty'
MODEL=DUTY/'reference.json'
RAILS=('VPWR','VGND')
VOLTS={'fast':1.32,'typ':1.20,'slow':1.08}


def read(p):
    return json.loads(p.read_bytes())


def sha(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def powers(folder,side):
    src=folder/(side+'.json')
    data=read(src)
    raw=(folder/(side+'.log')).read_text()
    assert data['instance_sums']==ACCOUNT['per_instance'](raw)
    audit=data['instance_sums'][1]
    body=raw.rsplit('---\n',1)[1].split('ENDINSTANCES')[0]
    assert hashlib.sha256(body.encode()).hexdigest()==audit['table']
    power={}
    clipped={}
    for line in body.splitlines():
        _,_,_,number,name=line.split()
        assert re.fullmatch(r'[a-zA-Z0-9_\.\[\]\\]+',name)
        assert name not in power
        value=float(number)
        if value<0:
            # Do not model the signed Liberty residual of a protection
            # diode as a supply source. Save the exact correction.
            assert name.startswith('ANTENNA_') and value>-1e-9,(name,value)
            clipped[name]=value
        power[name]=max(0.,value)
    assert len(power)==audit['count']
    total=math.fsum(power.values())
    assert abs(total+math.fsum(clipped.values())-audit['sum_W'][3])<1e-13
    return data,power,clipped


def run(project,case,side,out,factor):
    s=runpy.run_path(str(DUTY/'sweep.py'))
    base=project/'runs/wokwi'
    out.mkdir(parents=True)
    data,power,clipped=powers(case,side)
    supply=VOLTS[side]
    corner=data['corner']
    assert corner.startswith('nom_'+side+'_')
    for key,pattern in [('netlist','*-openroad-fillinsertion/*.nl.v'),('spef','*-openroad-rcx/nom/*.nom.spef')]:
        p,=base.glob(pattern)
        assert sha(p)==data[key]
    db,=base.glob('*-odb-cellfrequencytables/*.odb')
    ir,=base.glob('*-openroad-irdropreport')
    dbpath=str(db.relative_to(project))
    assert '+ read_db '+s['PROJECT']+'/'+dbpath in (ir/'openroad-irdropreport.log').read_text()
    libs=s['REF']['corners'][corner]
    for lib,h in libs.items():
        assert sha(s['PDK']/Path(lib).relative_to(s['PDKMNT']))==h
    lines=['define_corners '+corner,*['read_liberty -corner '+corner+' '+k for k in libs],
           'read_db /project/'+dbpath]
    for net,voltage in zip(RAILS,(supply,0),strict=True):
        lines.append(f'set_pdnsim_net_voltage -net {net} -voltage {voltage} -corner {corner}')
    for name,value in power.items():
        lines.append('set_pdnsim_inst_power -inst {'+name+'} -power '+format(factor*value,'.12g')+' -corner '+corner)
    for net in RAILS:
        lines.append(f'analyze_power_grid -net {net} -corner {corner} -voltage_file /out/{net}.csv')
        if factor==0:
            lines.append(f'write_pg_spice -net {net} -corner {corner} /out/{net}.spice')
    lines+=['puts "GRID COMPLETE"','exit']
    (out/'grid.tcl').write_text('\n'.join(lines)+'\n')
    cmd=['docker','run','--rm','--pull','never','--network','none','--read-only','--cap-drop','ALL',
         '--security-opt','no-new-privileges','--user',f'{os.getuid()}:{os.getgid()}','--cpus','1',
         '--memory','1800m','--memory-swap','1800m','-e','HOME=/tmp','--tmpfs','/tmp:rw,mode=1777,size=64m',
         '-w','/tmp','-v',f'{out}:/out:rw','-v',f'{project}:/project:ro','-v',f"{s['PDK']}:{s['PDKMNT']}:ro",
         s['REF']['container'],'openroad','-no_splash','-no_init','-threads','1','-exit','/out/grid.tcl']
    with (out/'grid.log').open('w') as log:
        subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=360)
    parse(out,data,power,clipped,case,side,factor,db)


def parse(out,data,power,clipped,case,side,factor,db):
    log=(out/'grid.log').read_text()
    assert 'GRID COMPLETE' in log and 'ERROR' not in log and 'WARNING' not in log
    volts=VOLTS[side]
    total=factor*math.fsum(power.values())
    rows={}

    for net,source in zip(RAILS,(volts,0),strict=True):
        assert f'All shapes on net {net} are connected.' in log
        body=log.split('Net              : '+net+'\n')[1].split('###')[0]
        fields=dict((k.strip(),v.strip().split()[0]) for k,v in (line.split(':') for line in body.splitlines() if ':' in line))
        assert fields['Corner']==data['corner']
        assert float(fields['Supply voltage'])==source
        path=out/(net+'.csv')
        names={}
        with path.open(newline='') as f:
            r=csv.reader(f)
            assert next(r)==['Instance','Terminal','Layer','X location','Y location','Voltage']
            for name,terminal,layer,x,y,v in r:
                assert terminal not in names.setdefault(name,set())
                names[name].add(terminal)
        assert names.keys()==power.keys()
        assert sum(map(len,names.values()))==len(power)+(6 if source else 0)
        # Check the coarse printed total separately. Instance order affects
        # single-precision summation. Never use that line as the injection
        # current or as an input to the independent solve.
        def fp32(x):
            return struct.unpack('<f',struct.pack('<f',x))[0]
        weight=0.
        for name in reversed(names):
            weight=fp32(weight+fp32(factor*power[name]))
        printed=float(fields['Total power'])
        rows[net]=dict(csv=sha(path),printed_W=printed,reverse32_W=weight,
                       node_avg_V=float(fields['Average IR drop']),node_max_V=float(fields['Worstcase IR drop']))
        if not factor:
            rows[net]['spice']=sha(out/(net+'.spice'))
    result=dict(source=sha(case/(side+'.json')),model=sha(MODEL),script=sha(Path(__file__)),
                scene=data['corner'],supply_V=volts,odb=sha(db),tcl=sha(out/'grid.tcl'),log=sha(out/'grid.log'),
                instances=len(power),clipped_W=clipped,load_factor=factor,total_W=total,rails=rows)
    (out/'raw.json').write_text(json.dumps(result,indent=2)+'\n')
    print('Collected',case.name,side,factor,len(power),'instances',
          round(total*1000,5),'mW',rows['VPWR']['printed_W'],format(weight,'.2e'),flush=True)


if __name__=='__main__':
    if not __debug__:
        sys.exit('Enable assertions.')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('project',type=Path)
    p.add_argument('activity',type=Path)
    p.add_argument('corner',choices=VOLTS)
    p.add_argument('out',type=Path)
    p.add_argument('--factor',choices=(0,1,2),type=int,default=1)
    a=p.parse_args()
    run(a.project.resolve(),a.activity.resolve(),a.corner,a.out.resolve(),a.factor)
