"""Standalone handover demo. Start on a new extraction. No Git or network needed."""
from pathlib import Path
import hashlib,os,json,subprocess as sp,sys
if not __debug__:raise RuntimeError('enable assertions')
root=Path(__file__).resolve().parent
os.chdir(root)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def read(p):return json.loads(Path(p).read_text())
def verify():
    sp.run(['sha256sum','--quiet','-c','SHA256SUMS'],check=True)
verify()
assert not Path('runs').exists()
os.environ.update(PYTHONDONTWRITEBYTECODE='1',PYTHONNOUSERSITE='1')
os.environ.pop('PYTHONPATH',None)
out=Path('runs/v8plus/handover')
out.mkdir(parents=True)
here=Path('experiments/v8plus/handover')
ref=read('challenge.json')
def run(name,cmd):
    log=out/(name+'.log')
    with log.open('x') as f:
        rc=sp.run(cmd,stdout=f,stderr=sp.STDOUT).returncode
    if rc:raise RuntimeError(f'{name} failed, inspect {log}')
    print('PASS',name,flush=True)
run('model',['bash','experiments/v8plus/protocols/build.sh'])
model=Path('runs/v8plus/protocols/cplus/cplus.so')
identity=sha(model)
assert (model.parent/'rtl.sha256').read_text().splitlines()==read('reference.json')['rtl']
# Different host compilers may produce different model bytes. Pin this build before the first client.
manifest=(here/'original.sha256').read_text().splitlines()
assert manifest[0].split()[1]==str(model)
manifest[0]=identity+'  '+str(model)
(out/'frozen.sha256').write_text('\n'.join(manifest)+'\n')
sys.path.insert(0,str(root/'experiments/v8plus/protocols'))
import l2
l2.LAB.mkdir(parents=True)
l2.prepare('i2c_2',[l2.step(l2.i2c_source(True,0x52,100),arg=165,drain=3,result=90)])
assert sha(l2.LAB/'i2c_2/boot.bin')==ref['original']
(l2.LAB/'result.json').write_text(json.dumps(dict(records=l2.records)))
def script(name,file,*args):run(name,[sys.executable,'-I','-B',here/file,*args])
script('peer','generate.py','a')
script('dynamic','relay.py','r1')
script('vectors','chain.py','a','create')
script('relay-vectors','relaycheck.py','create')
for name,k in [('reload','a'),('relay','r1')]:
    assert sha(out/k/'vectors.hex')==ref[name]
    files=[Path('src')/s for s in Path('test/sources.txt').read_text().splitlines()]
    assert len(files)==11
    exe=out/k/'sim.vvp'
    run(name+'-compile',['iverilog','-g2012','-DPPE_PORTABLE_RAM','-s','chain','-o',exe,*files,here/'chain.sv'])
    where=out/k/'rtl'
    where.mkdir()
    result=sp.run(['vvp','-N','../sim.vvp'],cwd=where,capture_output=True,text=True,timeout=300)
    (where/'run.log').write_text(result.stdout+result.stderr)
    assert result.returncode==0 and ref[name+'_message'] in result.stdout.splitlines()
    print(result.stdout.splitlines()[0],flush=True)
for path,fields in [('a/results.json',['records','captures']),('r1/relay.json',['trials','boot','images'])]:
    obj=read(out/path)
    data=json.dumps({k:obj[k] for k in fields},sort_keys=True,separators=(',',':'))
    assert hashlib.sha256(data.encode()).hexdigest()==ref[path]
verify()
assert identity==sha(model)
print('PASS 129 boot trials, 34 relay trials, two four-state RTL campaigns')
