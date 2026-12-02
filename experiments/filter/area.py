"""Compare the standalone filter and complete v3 engines with one Liberty corner."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
from experiments.filter.build_core import attach


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--liberty',type=Path,required=True)
    parser.add_argument('--base',type=Path,default=Path('experiments/v3/ppe_engine.v'))
    parser.add_argument('--out',type=Path,default=Path('runs/verification/filter/area'))
    args=parser.parse_args()
    out=args.out.resolve();out.mkdir(parents=True,exist_ok=True)
    library=args.liberty.resolve();yosys=shutil.which('yosys') or str(Path.home()/'opt/oss-cad-suite/bin/yosys')
    print(subprocess.check_output([yosys,'-V'],text=True).strip())
    print('liberty',library.name,hashlib.sha256(library.read_bytes()).hexdigest())
    unit=Path(__file__).resolve().with_name('ppe_sample_filter.v')
    base=args.base.resolve(); filtered=out/'engine_with_filter.v'
    filtered.write_text(attach(base.read_text())+'\n'+unit.read_text())
    for name,source,top in [('unit',unit,'ppe_sample_filter'),('base',base,'ppe_engine'),
                            ('filtered',filtered,'ppe_engine')]:
        stats=out/(name+'.json')
        script=f'''read_liberty -lib -ignore_miss_func "{library}"
read_verilog "{source}"
synth -flatten -noabc -top {top}
dfflibmap -liberty "{library}"
abc -liberty "{library}"
delete t:$scopeinfo
clean
check -assert -mapped
tee -o {stats} stat -json -liberty "{library}"
'''
        scriptfile=out/(name+'.ys');scriptfile.write_text(script)
        subprocess.run([yosys,'-Q','-q','-l',out/(name+'.log'),scriptfile],check=True)
        report=json.loads(stats.read_text())['design']
        print(name,report['num_cells'],report['area'],hashlib.sha256(source.read_bytes()).hexdigest())

if __name__=='__main__':main()
