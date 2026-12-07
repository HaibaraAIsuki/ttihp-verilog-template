"""Generate live-switch and malformed-load vectors, or replay them on one RTL/gate instance."""
from pathlib import Path
import hashlib,sys,json,struct,subprocess as sp
here=Path(__file__).resolve().parent
root=here.parents[2]
lab=root/'runs/v8plus'
base=lab.parents[1]
tools=root/'runs/ppe1/ci-iverilog13/usr/bin'
tag,mode=sys.argv[1:]
assert __debug__ and tag.isalnum() and mode in ('create','rtl','29','31','32','33')
d=lab/'handover'/tag
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text())
sp.run(['sha256sum','--quiet','-c',lab/'handover/frozen.sha256'],cwd=base,check=True)
meta=read(d/'results.json')
assert meta['source']==sha(here/'ram.ppe') and meta['script']==sha(here/'generate.py')
assert meta['frozen']==sha(lab/'handover/frozen.sha256')
def trace(name):
    f=d/(name+'.bin')
    assert sha(f)==meta['captures'][name]
    return list(struct.iter_unpack('6B',f.read_bytes()))
vectors=d/'vectors.hex'
if mode=='create':
    a,b,w=map(trace,('i2c','three','wrong'))
    assert all(s[8201][3]==81 and s[8202][1]==64 for s in [a,b,w])
    assert [s[-1][3] for s in [a,b,w]]==[193,193,224]
    rows=[];events=[]
    def emit(name,seq):
        events.append(dict(action=name,begin=len(rows),length=len(seq)))
        rows.extend(seq)
    def cmd(ui,status):return (1,ui,255,status,0,0)
    def cut(action):
        assert rows[-1][4]!=0
        return [(action,64,255,0,0,0),cmd(0,1),cmd(64,33),cmd(64,33)]
    def restart():return [cmd(32,0),cmd(0,1),cmd(0,1)]
    emit('old_complete',a)
    open_drain=next(n for n,x in enumerate(a) if x[4]==5)
    emit('old_both_low',a[:open_drain+1])
    emit('deselect_and_stale_start',cut(2))
    emit('restart_after_rejection',restart())
    emit('partial_new',b[6:6+8191])
    emit('premature_start', [cmd(64,33),cmd(0x80,33),cmd(64,33)])
    emit('restart_before_bad_crc',restart())
    emit('new_with_bad_crc',b[6:8201]+[cmd(b[8201][1]^1,97),cmd(64,97)])
    emit('restart_for_new',restart())
    emit('new_complete',b[6:])
    emit('new_bad_reply',w)
    push=next(n for n,x in enumerate(b) if x[4:]==(21,21))
    emit('new_driving_high',b[:push+1])
    emit('reset_and_stale_start',cut(3))
    emit('restart_before_old',restart())
    emit('old_restored',a[6:])
    with vectors.open('x') as f:
        for action,u,p,status,oe,val in rows:
            f.write(f'{action:x} {u:02x} {p:02x} {status:02x}{oe:02x}{val:02x}\n')
    (d/'plan.json').write_text(json.dumps(dict(events=events,rows=len(rows),vectors=sha(vectors),source=sha(Path(__file__))),indent=2)+'\n')
    print(len(rows),'clocks')
    sys.exit()
