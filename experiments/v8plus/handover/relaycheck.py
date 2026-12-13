"""Recheck single-boot relay behavior on the four-state model or a completed gate netlist."""
import sys,hashlib,json,subprocess as sp,struct
from pathlib import Path
here=Path(__file__).resolve().parent
root=here.parents[2]
lab=root/'runs/v8plus'
base=lab.parents[1]
tools=root/'runs/ppe1/ci-iverilog13/usr/bin'
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def read(f):return json.loads(f.read_text())
assert __debug__
mode,=sys.argv[1:]
assert mode in ['create','rtl','29','31','32','33']
d=lab/'handover/r1'
r=read(d/'relay.json')
assert r['seed']==13020
assert r['boot']==sha(d/'boot.bin')
for name,h in r['inputs'].items():assert h==sha((d if name=='images.hpp' else here)/name)
sp.run(['sha256sum','--quiet','-c',lab/'handover/frozen.sha256'],cwd=base,check=True)
assert sha(lab/'handover/frozen.sha256')==r['frozen']
vectors=d/'vectors.hex'
seq=bytearray()
for i,idx in [(0,31),(1,0),(31,30)]:
    p=d/f'{idx}.bin'
    assert sha(p)==r['trials'][i]['sha256']
    seq.extend(p.read_bytes())
body=''.join(f'{a:x} {u:02x} {p:02x} {s:02x}{e:02x}{v:02x}\n' for a,u,p,s,e,v in struct.iter_unpack('6B',seq))
assert mode=='create'
with vectors.open('x') as f:f.write(body)
