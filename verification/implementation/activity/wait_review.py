#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Compare the two CPU loops on each layout, holding workload and corner fixed."""
import argparse
import itertools
from pathlib import Path
import runpy
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from supplement import CORNERS, PROFILES, REFERENCE, ROOT, SIDES, close, identity, read, reconcile


def review(release):
    root=REFERENCE/('release' if release else 'selected')
    netlist,spef=identity(root)
    expected=read(root/'connectivity.json')['components']
    program=runpy.run_path(str(ROOT/'programs/v10/wait.py'))
    modes=('strong',) if release else ('matched','expanded')
    keys=set()
    totals={}
    for mode,profile in itertools.product(modes,PROFILES):
        key=f'{mode}-{profile}'
        options=[0,1,8] if release and profile=='peak' else [8]
        for n in options:
            fixed=[]
            for corner,side in zip(CORNERS,SIDES,strict=True):
                if n!=8 and side!='typ':
                    continue
                name=f'{key}-{n}-{side}.json'
                keys.add(name)
                item=read(root/'idle'/name)
                base=read(root/'activity'/f'{key}-{side}.json')
                for field in ('corner','annotated','unannotated','tcl','spef','clock','netlist',
                              'bench','inputs','first_ps','last_ps'):
                    assert item[field]==base[field],(name,field)
                assert item['corner']==corner and item['netlist']==netlist and item['spef']==spef
                assert item['unannotated']==0 and item['annotated']>100000
                assert item['vcd']!=base['vcd']
                w,old=item['workload'],base['workload']
                assert (w['mode'],w['profile'],w['groups'],w['bytes'])==(mode,profile,128,512)
                assert (w['base_boot'],w['base_trace'])==(old['boot'],old['vectors'])
                assert w['post_fire_pc']==(0x56c if release else 0x69c) and w['shift_count']==n
                assert set(w)-set(old)=={'base_boot','base_trace','post_fire_pc','shift_count','image'}
                assert {k for k in old if w[k]!=old[k]}=={'input','vectors','boot'}
                if not release:
                    assert (w['base_boot'],w['boot'],w['image'])==(program['BASE'],program['BOOT'],program['HOST'])
                    ref=read(REFERENCE/'release/idle'/f'strong-{profile}-8-{side}.json')['workload']
                    assert ref['first']-w['first']==827
                    for k in ('groups','bytes','timing','active_cycles'):
                        assert ref[k]==w[k]
                    assert (ref['payload']==w['payload'])==(mode=='matched')
                stats=item['instance_sums']
                reconcile(item['power_W'],stats)
                assert stats[1]['count']==expected
                assert stats[1]['names']==base['instance_sums'][1]['names']
                close(item['total_mW'],stats[1]['sum_W'][3]*1000,1e-10)
                close(item['nJ_per_byte'],w['active_cycles']*0.02*item['total_mW']/512,1e-9)
                fixed.append((w,item['vcd'],item['netlist'],item['bench'],item['inputs']))
                before,after=base['total_mW'],item['total_mW']
                totals[mode,profile,n,side]=after
                print(f"{mode:9} {profile:7} {n} shifts {side:4} {before:.6f} -> {after:.6f} mW "
                      f"({(after/before-1)*100:+.3f}%) {item['nJ_per_byte']:.6f} nJ/B")
            assert all(row==fixed[0] for row in fixed)
    assert keys=={p.name for p in (root/'idle').glob('*.json')}
    if release:
        pilots={n:totals['strong','peak',n,'typ'] for n in (0,1,8)}
        assert min(pilots,key=pilots.get)==8
    print('PASS',len(keys),'power records with unchanged sampling windows and workloads')


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Enable assertions.')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--release',action='store_true')
    review(p.parse_args().release)
