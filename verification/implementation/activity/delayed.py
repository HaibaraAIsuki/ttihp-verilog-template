#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Place each inertial cell delay inside a wrapper to expose delayed VCD pins."""
import argparse
import json
from pathlib import Path
import re
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/'propagation'))
from translate import MOD, ARG, sha

DRIVE={'Q','X','Y','A_DOUT','L_HI','L_LO'}
DELAY=re.compile(r'(?m)^ wire (__delay_\d+); assign #\(([.0-9]+),([.0-9]+)\) (\S+) = (\S+) ;\n')


def names(raw):
    raw=raw.strip()
    if not raw:
        return []
    if raw.startswith('{'):
        assert raw.endswith('}')
        raw=raw[1:-1]
    return [a.strip() for a in raw.split(',')]


def encode(items):
    if not items:
        return ''
    parts=', '.join(z+' ' for z in items)
    return '{'+parts+'}' if len(items)>1 else parts


def wrapper(label,master,ports,delays):
    io=[]
    local=[]
    mapping=[]
    for port,width in ports:
        if not width:
            mapping.append('.'+port+'()')
            continue
        bus=f'[{width-1}:0] ' if width>1 else ''
        drive=port in DRIVE
        io.append(('output' if drive else 'input')+' wire '+bus+port)
        wire='internal_'+port if drive else port
        mapping.append('.'+port+'('+wire+')')
        if drive:
            local.append('wire '+bus+wire+';')
            for i in range(width):
                bit=f'[{width-1-i}]' if bus else ''
                pair=delays[port,i]
                expr='' if pair is None else '#('+','.join(pair)+') '
                local.append('assign '+expr+port+bit+' = '+wire+bit+';')
    return ('module '+label+'('+','.join(io)+');\n'+'\n'.join(local)+'\n'+
            master+' cell_under_test ('+', '.join(mapping)+');\nendmodule\n')


def build(screen,out):
    out.mkdir(parents=True)
    report=json.loads((screen/'translation.json').read_bytes())
    assert sha(screen/'probe.v')==report['probe']
    raw=(screen/'probe.v').read_text()
    pairs=DELAY.findall(raw)
    assert len(pairs)==report['nonzero_delay_assignments']
    lookup={alias:(dest,(r,f)) for alias,r,f,dest,src in pairs if alias==src}
    assert len(lookup)>30000
    # The public output pins retain a second assignment representing
    # interconnect from the cell output to the external receiver.
    bundled=set()
    compiled={}
    wrappers=[]
    count=0
    def instance(m):
        nonlocal count
        master,inst,arguments=m.groups()
        ports=[]
        payload=[]
        delays={}
        for port,rawargs in ARG.findall(arguments):
            nets=names(rawargs)
            ports.append((port,len(nets)))
            if port in DRIVE:
                for i,alias in enumerate(nets):
                    if alias in lookup:
                        dest,pair=lookup[alias]
                        assert alias not in bundled
                        bundled.add(alias)
                        nets[i]=dest
                        delays[port,i]=pair
                    else:
                        assert not alias.startswith('__delay_')
                        delays[port,i]=None
            if nets:
                payload.append('.'+port+'('+encode(nets)+')')
        if not any(delays.values()):
            return m[0]
        count+=1
        key=(master,tuple(ports),tuple(delays.items()))
        if key not in compiled:
            label='timed_cell_'+str(len(compiled))
            compiled[key]=label
            wrappers.append(wrapper(label,master,ports,delays))
        return ' '+compiled[key]+' '+inst+' ('+', '.join(payload)+');'
    body=MOD.sub(instance,raw)
    external=set(lookup)-bundled
    assert all(lookup[a][0].startswith(('uo_out[','uio_out[','uio_oe[')) for a in external)
    body=DELAY.sub(lambda m:'' if m[1] in bundled else m[0],body)
    assert len(DELAY.findall(body))+len(bundled)==len(pairs)
    assert not (bundled & set(re.findall('__delay_[0-9]+',body)))
    assert count+len(MOD.findall(body))==report['instances']
    assert sum(s.count('assign #') for s in wrappers)>0
    path=out/'timed.v'
    path.write_text(body+'\n'+'\n'.join(wrappers))
    info=dict(screen=report,wrapped_instances=count,wrappers=len(wrappers),
              pin_arcs=len(bundled),receiver_arcs=len(pairs)-len(bundled),
              outside_ports=len(external),script=sha(Path(__file__)),timed=sha(path))
    (out/'timed.json').write_text(json.dumps(info,indent=2)+'\n')
    print('Wrapped',count,'cells with',len(bundled),'output delays and',info['receiver_arcs'],'receiver delays')


if __name__=='__main__':
    if not __debug__:
        sys.exit('Enable assertions.')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('propagation',type=Path)
    p.add_argument('out',type=Path)
    a=p.parse_args()
    build(a.propagation,a.out)
