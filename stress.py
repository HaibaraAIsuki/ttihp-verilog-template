# SPDX-License-Identifier: Apache-2.0
"""Rebuild the independent RMII driver, then transfer two opaque objects per rate."""
from pathlib import Path
import hashlib, json, subprocess as sp, sys
if not __debug__:raise RuntimeError("assertions required")
base=Path(__file__).resolve().parent
sys.path.insert(0,str(base))
import traffic
import objects
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(p.read_text())
out=base/'runs/bulk'
out.mkdir()
model=base/'runs/v8plus/protocols/cplus/cplus.so'
identity=(base/'model.sha256').read_text().strip()
assert sha(model)==identity
sp.run(['g++','-std=c++17','-O2','-Wall','-Wextra','-Werror',base/'bulk.cpp',model,'-o',out/'driver'],check=True)
ref=read(base/'reference.json')['bulk']
assert {str(k):hashlib.sha256(v).hexdigest() for k,v in objects.objects.items()}==ref['objects']
results={}
for speed in (100,10):
    objects.counts.update({1:0,2:0})
    stats=traffic.run(speed)
    assert json.loads(json.dumps(stats))==ref['rates'][str(speed)]
    assert objects.counts=={1:707,2:707}
    host=(out/f'{speed}.rx').read_bytes()
    frames=[]
    for i in range(707):
        pos=i*3053
        assert host[pos+3052]==16
        raw=bytes(lo|hi<<4 for lo,hi in zip(host[pos:pos+3052:2],host[pos+1:pos+3052:2]))
        assert raw[:8]==traffic.PRE and traffic.expected_good(raw)
        frames.append(raw[22:-4])
    decoded=objects.recover(frames)
    assert hashlib.sha256(decoded).hexdigest()==ref['objects']['2']
    for bad in (frames[:-1],[frames[1],frames[0]]+frames[2:],[frames[0]]+frames[:-1]):
        try:objects.recover(bad)
        except ValueError:continue
        raise AssertionError('host accepted missing, swapped or repeated frame')
    assert sha(model)==identity
    # Reconstruct the outgoing object from sampled dibits, independently of TX source hashes.
    dibits=(out/f'{speed}.rx.tx').read_bytes()
    assert len(dibits)*(100//speed)==stats['tx_enabled_clocks']
    count=707*1526*4
    data=bytes(a|(b<<2)|(c<<4)|(d<<6) for a,b,c,d in zip(*(dibits[i:count:4] for i in range(4))))
    assert len(data)==707*1526
    transmitted=bytearray()
    for n in range(707):
        frame=data[n*1526:(n+1)*1526]
        assert frame[:8]==traffic.PRE and traffic.expected_good(frame)
        src,seq,total,size=objects.header.unpack_from(frame,22)
        assert (src,seq,total,size)==(1,n,1<<20,min(1484,(1<<20)-len(transmitted)))
        assert not any(frame[38+size:-4])
        transmitted.extend(frame[38:38+size])
    assert transmitted==objects.objects[1]
    assert hashlib.sha256(transmitted).hexdigest()==ref['objects']['1']
    (out/f'{speed}.sent').write_bytes(transmitted)
    (out/f'{speed}.received').write_bytes(decoded)
    results[str(speed)]=stats
(out/'report.json').write_text(json.dumps(dict(model=identity,rates=results,negative_per_rate=3),indent=2)+'\n')
