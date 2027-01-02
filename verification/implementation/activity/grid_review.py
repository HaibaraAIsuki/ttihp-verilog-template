#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check the power-grid summaries against the same workload-specific instance totals."""
import argparse
import itertools
import math
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from grid import VOLTS, MODEL, read, sha

ARCHIVE=HERE.parents[2]/'evidence/v10/physical'


def close(x,y,eps=1e-10):
    assert math.isclose(x,y,rel_tol=1e-9,abs_tol=eps),(x,y)


def review(release):
    root=ARCHIVE/('release' if release else 'selected')
    modes=('release','strong','wait-strong') if release else (
        'compatible','reprogrammed','matched','expanded','wait-matched','wait-expanded')
    screen=root/'grid'
    points={}
    baselines={}
    topology={}
    scenarios={}
    names=set()
    for mode,profile,side in itertools.product(modes,('peak','reserve'),VOLTS):
        prefix=mode+'-'+profile
        folder,work=(('idle',prefix[5:]+'-8') if mode.startswith('wait-') else ('activity',prefix))
        source=root/folder/f'{work}-{side}.json'
        row=read(source)
        assert row['workload']['mode']==mode.removeprefix('wait-') and row['workload']['profile']==profile
        for factor in ((1,2) if mode in ('strong','matched') and side=='typ' and profile=='peak' else (1,)):
            item=f'{prefix}-'+(side if factor==1 else 'double')+'.json'
            names.add(item)
            v=read(screen/item)
            raw=v['raw']
            base=v['zero']
            assert v['solver']==sha(HERE/'grid_solve.py')
            assert raw['source']==sha(source) and raw['script']==sha(HERE/'grid.py') and raw['model']==sha(MODEL)
            assert raw['instances']==row['instance_sums'][1]['count']
            assert raw['supply_V']==VOLTS[side] and raw['scene']==row['corner'] and raw['load_factor']==factor
            assert all(k.startswith('ANTENNA_') and -1e-9<w<0 for k,w in raw['clipped_W'].items())
            close(factor*(row['total_mW']*.001-math.fsum(raw['clipped_W'].values())),raw['total_W'],1e-13)
            assert base['load_factor']==base['total_W']==0
            assert baselines.setdefault(side,base)==base
            for field in ('scene','supply_V','odb','instances','script','model'):
                assert raw[field]==base[field]
            zero_source=root/'activity'/('strong-peak-' if release else 'matched-peak-')
            assert base['source']==sha(zero_source.with_name(zero_source.name+side+'.json'))
            assert 0<=v['median_loss_V']<=v['p99_loss_V']<=v['worst_loss_V']<raw['supply_V']
            assert len(v['memories_V'])==6 and max(v['memories_V'].values())<=v['worst_loss_V']
            close(v['VPWR'][0]+v['VGND'][0],v['worst_loss_V'])
            for net,extra in [('VPWR',6),('VGND',0)]:
                rail=v['rails'][net]
                assert rail['terminals']==raw['instances']+extra
                assert 0<v['powered_loss_V']<=v['worst_loss_V']
                assert rail['nodes']>100000 and rail['sources']>100
                size=tuple(rail[k] for k in ('nodes','sources','resistors','terminals','duplicates'))
                assert topology.setdefault(net,size)==size
                for obs in (base['rails'][net],raw['rails'][net]):
                    assert obs['printed_W']==float(format(obs['reverse32_W'],'.2e'))
                assert base['rails'][net]['printed_W']==0 and base['rails'][net]['node_max_V']>0
                assert rail['delta_error_V']<=1.001e-6 and rail['omitted_error_V']>1e-5
                assert rail['background_error_V']<=.501e-6+5.01e-4*rail['background']['node_max_V']
                for circuit in (rail,rail['background']):
                    assert 0<circuit['demand_A'] and circuit['kcl_A']<1e-11
                    assert abs(circuit['demand_A']-circuit['source_A'])<1e-10
                assert abs(rail['demand_A']*raw['supply_V']-raw['total_W'])<1e-13
                assert v[net][0]<=rail['terminal_max_V']<=rail['node_max_V']<raw['supply_V']
            if factor==2:
                ref=scenarios[mode,profile,side]
                # An independent double-load solve must scale linearly.
                for value in ('worst_loss_V','median_loss_V','p99_loss_V','powered_loss_V'):
                    close(v[value],2*ref[value],1e-12)
                for key,loss in v['memories_V'].items():
                    close(loss,2*ref['memories_V'][key],1e-12)
            else:
                scenarios[mode,profile,side]=v
            points[item]=v
    assert len({v['raw']['odb'] for v in points.values()})==1
    assert names=={p.name for p in screen.glob('*.json')}
    for mode in modes:
        selected=[(v['worst_loss_V'],p,s,v['instance']) for (m,p,s),v in scenarios.items() if m==mode]
        worst,profile,side,inst=max(selected)
        print(f'{mode:15} max paired loss {1000*worst:.3f} mV {profile} {side} {inst}')
    print('PASS',root.name,len(scenarios),'static IR estimates and one doubled-load control')


if __name__=='__main__':
    if not __debug__:
        sys.exit('Enable assertions.')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--release',action='store_true')
    review(p.parse_args().release)
