# SPDX-License-Identifier: Apache-2.0
"""Compare local and hosted release files while isolating date metadata.

The GDS normalizer masks only the two six-field dates in standard BGNSTR and
BGNLIB records. It retains record order, names, layers, references, transforms,
cell geometry and every other byte. It never modifies either input.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct

TOP='tt_um_haibara_ppe1'


def gds_record_hash(path):
    h=hashlib.sha256();count=0
    with path.open('rb') as f:
        while header:=f.read(4):
            if len(header)!=4:raise ValueError('short GDS record header')
            n,typ,dt=struct.unpack('>HBB',header)
            if n<4 or n%2:raise ValueError('malformed GDS record length')
            body=f.read(n-4)
            if len(body)!=n-4:raise ValueError('short GDS record body')
            if (typ,dt) in ((1,2),(5,2)):
                if n!=28:raise ValueError('malformed GDS date record')
                body=bytes(24);count+=1
            h.update(header);h.update(body)
    if count<2:raise ValueError('GDS missing structure/library dates')
    return h.hexdigest(),count


def describe(root):
    gds=root/f'{TOP}.gds';spef=root/f'{TOP}.nom.spef'
    gh,records=gds_record_hash(gds)
    lines=spef.read_bytes().splitlines(keepends=True)
    dates=[line for line in lines if line.startswith(b'*DATE ')]
    if len(dates)!=1:raise ValueError('SPEF must have exactly one *DATE record')
    return {'raw_gds_sha256':hashlib.sha256(gds.read_bytes()).hexdigest(),
            'normalized_gds_sha256':gh,'gds_date_records':records,
            'raw_spef_sha256':hashlib.sha256(spef.read_bytes()).hexdigest(),
            'spef_without_date_sha256':hashlib.sha256(b''.join(l for l in lines if l not in dates)).hexdigest(),
            'netlist_sha256':hashlib.sha256((root/f'{TOP}.v').read_bytes()).hexdigest(),
            'lef_sha256':hashlib.sha256((root/f'{TOP}.lef').read_bytes()).hexdigest()}


def compare(a,b):
    l,r=describe(a),describe(b)
    keys=('normalized_gds_sha256','gds_date_records','spef_without_date_sha256','netlist_sha256','lef_sha256')
    return {'local':l,'hosted':r,'matched':{k:l[k]==r[k] for k in keys}}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('local',type=Path);p.add_argument('hosted',type=Path);p.add_argument('--out',type=Path)
    a=p.parse_args();result=compare(a.local,a.hosted);s=json.dumps(result,indent=2)+'\n'
    if a.out:a.out.write_text(s)
    print(s,end='')
    raise SystemExit(0 if all(result['matched'].values()) else 1)
