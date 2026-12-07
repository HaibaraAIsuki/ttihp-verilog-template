"""Direct no-PDK RTL check. Only stdlib, iverilog and vvp are required."""
from pathlib import Path
import os,subprocess as sp,hashlib,json,sys
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here))
import peer
d=here/'build'
d.mkdir(exist_ok=True)
os.chdir(d)
records=json.loads((here/'fixtures.json').read_text())
src=here.parent/'src'
sources=[src/f for f in (here/'sources.txt').read_text().splitlines()]
sp.run(['iverilog','-g2012','-s','unified_check','-DPPE_PORTABLE_RAM','-DSIM',
        *sources,here/'check.sv','-o','smoke.vvp'],check=True)
for speed in (10,100):
    fixture=records[str(speed)]
    boot=(here/f'{speed}.hex').read_bytes()
    assert hashlib.sha256(boot).hexdigest()==fixture['boot']
    (d/f'{speed}.hex').write_bytes(boot)
    model=peer.make(speed,True)
    sp.run(['vvp','-N','smoke.vvp',f'+case={speed}'],check=True)
    results=peer.inspect(speed,model,True)
    assert all(results[k]==fixture[k] for k in results)
    assert hashlib.sha256((d/f'{speed}.trace').read_bytes()).hexdigest()==fixture['trace']
    print('PASS',speed,'pin capture matches archived digest',fixture['trace'])
