# SPDX-License-Identifier: Apache-2.0
"""Standalone runner. Run once on a clean extraction with python3 -I -B replay.py."""
import binascii,hashlib,json,os,platform,shutil,subprocess as sp,sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
if not __debug__:raise RuntimeError('assertions required')
base=Path(__file__).resolve().parent
os.chdir(base)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text())
def digest(x):return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def require_files():
    sp.run(['sha256sum','--quiet','-c','SHA256SUMS'],check=True)
require_files()
assert not Path('runs').exists(),'Use a fresh extraction'
logs=base/'runs/logs'
logs.mkdir(parents=True)
lab=base/'runs/v8plus'
lib=lab/'protocols/cplus'
os.environ.update(GIT_ALLOW_PROTOCOL='none',PYTHONNOUSERSITE='1',PYTHONDONTWRITEBYTECODE='1')
os.environ.pop('PYTHONPATH',None)
sys.path.insert(0,str(base/'tools'))
import assembler
ref=read(base/'reference.json')
tools={cmd:sp.check_output([cmd,'--version'],text=True).splitlines()[0] for cmd in ['verilator','make','g++','riscv64-unknown-elf-g++','riscv64-unknown-elf-objcopy']}
tools['python']=platform.python_version()
header=''
for name,src in [('uart','programs/uart_tx.ppe'),('spi','programs/spi.ppe'),('pulses','experiments/v8/sdk/pulses.ppe')]:
    words=assembler.assemble(Path(src).read_text(),encoder=assembler.encode_v6,limit=256)
    crc=binascii.crc_hqx(b''.join(v.to_bytes(2,'big') for v in words),65535)
    header+=f'constexpr ppe::u16 {name}_data[]={{'+','.join(map(hex,words))+'};\n'
    header+=f'constexpr ppe::Image {name}={{{name}_data,{len(words)},{crc}}};\n'
gen=base/'runs/v8/sdk/images.hpp'
gen.parent.mkdir(parents=True)
gen.write_text(header)
assert sha(gen)==ref['images']
def launch(case,args):
    log=logs/(case.replace('/','-')+'.log')
    with log.open('x') as f:
        status=sp.run(args,stdout=f,stderr=sp.STDOUT).returncode
    if status:raise RuntimeError(f'{case} returned {status}, inspect {log}')
    print('PASS',case,flush=True)
    return sha(log)
launch('firmware',[sys.executable,'-I','-B',base/'sdk/firmware.py'])
for speed in (10,100):
    assert sha(base/f'sdk/build/{speed}.hex')==sha(base/f'test/{speed}.hex')
launch('build',['bash','experiments/v8plus/protocols/build.sh'])
model=lib/'cplus.so'
identity=sha(model)
(base/'model.sha256').write_text(identity+'\n')
assert (lib/'rtl.sha256').read_text().splitlines()==ref['rtl']
for name in ('audio','clocked','usb','tdm8'):
    p=lab/name
    p.mkdir()
    (p/(name+'.so')).hardlink_to(model)
    shutil.copyfile(lib/'rtl.sha256',p/'rtl.sha256')
def run(case):
    assert sha(model)==identity
    h=launch(case,[sys.executable,'-B',base/'experiments/v8plus'/(case+'.py')])
    assert sha(model)==identity
    return case,h
records=dict([run('protocols/run')])
# The transmitter consumes the CAN frame generator executable from can/run.
other=[k for k in ref['commands'] if k not in ('protocols/run','can/transmit')]
other.sort(key=lambda k:k not in ("process/clients","optical/check","serial/clients"))
with ThreadPoolExecutor(2) as pool:records.update(pool.map(run,other))
records.update([run('can/transmit')])
assert len(records)==21 and sorted(records)==sorted(ref['commands'])
launch('ether',[sys.executable,'-I','-B',base/'ether.py'])
eth=read(base/'ether/report.json')
assert eth['sequence']==[10,100,10] and eth['model']==identity==sha(model)
assert eth['rates']==ref['ethernet']
launch("stress",[sys.executable,"-I","-B",base/"stress.py"])
bulk=read(base/"runs/bulk/report.json")
assert bulk["model"]==identity==sha(model) and bulk["rates"]==ref["bulk"]["rates"] and bulk["negative_per_rate"]==3
checked={}
for name,c in ref['comparisons'].items():
    data=read(base/name)
    if c['fields']:data={k:data[k] for k in c['fields']}
    h=digest(data)
    assert h==c['verified_sha256'],name
    checked[name]=h
assert len(checked)==39
for i in range(1,41):
    row=ref['mapping'][str(i)]
    if i in (38,39):assert row['evidence']==eth['rates']['10' if i==38 else '100']['trace']
    else:assert row['evidence'] in checked
assert {r['fd'] for r in read(base/'experiments/v8plus/can/results.json')['cases']}=={0,1}
require_files()
report=dict(bulk=bulk,model=identity,tools=tools,manifest=sha(base/'SHA256SUMS'),commands=records,verified=checked,ethernet=eth['rates'],mapping=ref['mapping'])
(base/'runs/result.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
print('PASS 40 baseline roles, 21 commands, 39 comparisons and 10/100/10 reload')
