#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check launch energy separately from service and compare two propagation models."""
import argparse
import itertools
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
sys.path.insert(0,str(HERE))
from launch import GO, program
from supplement import CORNERS, PROFILES, REFERENCE, SIDES, close, digest, identity, read, reconcile


def validate(row,activity):
    for k in ('netlist','spef','corner','annotated','unannotated','tcl','clock','inputs'):
        assert row[k]==activity[k],k
    assert row['annotated']>100000 and row['unannotated']==0
    assert row['vcd']!=activity['vcd']
    w=row['workload']
    assert row['first_ps']==w['first']*20000-1 and row['last_ps']==w['samples']*20000
    assert w['active_cycles']==w['samples']-w['first']
    audit=row['instance_sums']
    reconcile(row['power_W'],audit)
    for i in (0,1):
        for k in ('names','count'):
            assert audit[i][k]==activity['instance_sums'][i][k]
    close(row['total_mW'],1000*audit[1]['sum_W'][3],1e-10)
    energy=row['total_mW']*.02*w['active_cycles']
    if w.get('phase')=='launch':
        assert w['first']==GO+1 and w['samples']==w['fire']+1
        assert w['parent']==activity['workload']['vectors']
        assert w['fire']<activity['workload']['first']
        assert w['releases']==w['groups']==w['bytes']==0 and 'nJ_per_byte' not in row
        close(row['launch_nJ'],energy,1e-10)
    else:
        assert w==activity['workload'] and w['groups']==128 and w['bytes']==512
        assert row['bench']==activity['bench']
        close(row['nJ_per_byte'],energy/w['bytes'],1e-10)


def startup(root,release):
    names=set()
    net,spef=identity(root)
    for key in (('release','strong') if release else ('compatible','matched')):
        activity=None
        for side,corner in zip(SIDES,CORNERS,strict=True):
            name=key+'-'+side+'.json'
            names.add(name)
            row=read(root/'launch'/name)
            base=read(root/'activity'/(key+'-peak-'+side+'.json'))
            assert row['corner']==corner and row['netlist']==net and row['spef']==spef
            w=row['workload']
            assert w['mode']==key and w['profile']=='peak' and w['phase']=='launch'
            assert w['boot']==base['workload']['boot']
            assert all(w[k]==v for k,v in program(key).items())
            validate(row,base)
            fixed=(w,row['vcd'],row['bench'])
            if activity is None:
                activity=fixed
            assert activity==fixed
            if key=='compatible':
                ref=read(REFERENCE/'release/launch'/('release-'+side+'.json'))
                for k in ('boot','vectors','sequence','mmio','requests','fire','active_cycles'):
                    assert ref['workload'][k]==w[k]
            print(f"{key:12} {side:5} {w['active_cycles']:5} clocks {row['total_mW']:.5f} mW {row['launch_nJ']*.001:.6f} uJ")
    assert {p.name for p in (root/'launch').glob('*.json')}==names
    print('PASS',len(names),'post-GO launch windows')


def timed(root,release):
    names=set()
    translation=read(root/'propagation/typ-translation.json')
    net,spef=identity(root)
    record=None
    for key,profile,wait in itertools.product(('strong',) if release else ('matched','expanded'),PROFILES,(False,True)):
        stem=key+'-'+profile
        name=('wait-' if wait else '')+stem+'-typ.json'
        names.add(name)
        row=read(root/'timed'/name)
        base=read(root/('idle' if wait else 'activity')/(stem+('-8' if wait else '')+'-typ.json'))
        assert row['netlist']==net and row['spef']==spef
        validate(row,base)
        proof=row['propagation']
        if record is None:
            record=proof
        assert proof==record and proof['screen']==translation
        assert proof['script']==digest(HERE/'delayed.py') and proof['wrapped_instances']>30000
        assert proof['pin_arcs']+proof['receiver_arcs']==translation['nonzero_delay_assignments']
        assert proof['pin_arcs']>=proof['wrapped_instances'] and proof['outside_ports']<=24
        ev=row['events']
        assert ev['injected']==0 and ev['samples']==row['workload']['samples'] and ev['high_ps']==10000
        assert ev['releases']==row['workload']['releases'] and ev['latest_ps']<16000
        delta=100*(row['total_mW']/base['total_mW']-1)
        print(f"{name:32} {base['total_mW']:.5f} to {row['total_mW']:.5f} mW ({delta:+.3f}%)")
    assert names=={p.name for p in (root/'timed').glob('*.json')}
    print('PASS',len(names),'typical delay sensitivity screens')


if __name__=='__main__':
    if not __debug__:
        sys.exit('Enable assertions.')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--release',action='store_true')
    p.add_argument('--only',choices=('launch','timed'))
    args=p.parse_args()
    root=REFERENCE/('release' if args.release else 'selected')
    if args.only in (None,'launch'):
        startup(root,args.release)
    if args.only in (None,'timed'):
        timed(root,args.release)
