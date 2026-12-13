"""Boot both Ethernet images consecutively in the same public-tick model used for other roles."""
from pathlib import Path
import sys,os,hashlib,json,ctypes as c
assert __debug__
lab=Path(__file__).resolve().parent
out=lab/'ether'
out.mkdir(exist_ok=False)
os.chdir(out)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
test=lab/'test'
sys.path.insert(0,str(test))
import peer
model=lab/'runs/v8plus/protocols/cplus/cplus.so'
assert sha(model)==(lab/'model.sha256').read_text().strip()
tick=c.CDLL(str(model)).tick
tick.argtypes=[c.c_uint]*3
tick.restype=c.c_uint
fixtures=json.loads((test/'fixtures.json').read_text())
def exercise(speed):
    clocks=0
    trace=hashlib.sha256()
    def route(x):return ((x&15)<<4)|(x>>4) if speed==100 else x
    def step(ui=0,pads=0,reset=1):
        nonlocal clocks
        clocks+=1
        raw=tick(reset,ui,pads)
        trace.update(bytes([reset,ui,pads])+raw.to_bytes(3,'big'))
        return raw
    def wait(oe):
        for _ in range(30000):
            v=step()
            if v>>8&255==oe:return v
            assert not oe or not (v>>8&255)
        raise AssertionError((speed,oe,clocks))
    def stream():
        assert wait(15)==0x100f08
        step(0x19,0xe0)
        assert step(0,0xf0)&255==13
        assert step(32,128)==0x3e0f0e
        step(0,128)
        assert step()>>16==0x90
        wait(0)
    for n in range(8):assert not step(reset=int(n>=4))&65535
    rec=fixtures[str(speed)]
    image=lab/'sdk/build'/f'{speed}.hex'
    assert sha(image)==rec['boot']
    data=bytes(int(x,16) for x in image.read_text().split())
    assert len(data)==8196
    for x in data:assert not step(x)&65535
    assert step()>>16==0x51
    step(0x40)
    assert wait(1)&1
    wait(0)
    stream()
    first=wait(route(15))
    assert route(first>>16)==0x90
    vectors=peer.make(speed,True)
    tr=out/f'{speed}.trace'
    with tr.open('w') as log:
        for ui,pads in vectors[0]:
            v=step(route(ui),route(pads))
            assert route(v>>8&255)==15
            print(f'{route(v>>16):02x} {route(v&255):02x}',file=log)
    obs=peer.inspect(speed,vectors,True)
    assert all(rec[k]==v for k,v in obs.items()) and sha(tr)==rec['trace']
    wait(0)
    stream()
    assert wait(1)&1
    wait(0)
    for _ in range(500):last=step()
    assert last==0xc10000
    return dict(boot=sha(image),trace=sha(tr),observations=obs,clocks=clocks,stimulus_output=trace.hexdigest())
results={str(s):exercise(s) for s in (10,100,)}
assert exercise(10)==results["10"]
print(results)
(out/'report.json').write_text(json.dumps(dict(sequence=[10,100,10],model=sha(model),script=sha(Path(__file__)),peer=sha(test/'peer.py'),rates=results),indent=2)+'\n')
