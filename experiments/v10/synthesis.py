#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Recreate the area comparisons using one TT synthesis recipe for every variant."""
import argparse
from collections import Counter
import csv
from decimal import Decimal
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path.insert(0,str(ROOT/'verification/v10/netlist'))
from capture import IMAGE, PRODUCT, REVISION, SYNTH, digest

WORK=Path('/home/runner/work/ttihp-verilog-template/ttihp-verilog-template')
STEP=Path('runs/wokwi/06-yosys-synthesis')
PDK=Path('/home/runner/.ciel/ciel/ihp-sg13/versions')/REVISION
DRIVER=('/nix/store/v89gwygkmm1rrb8pn8s5nalpc3by2n3c-python3-3.14.10-env'
        '/lib/python3.14/site-packages/librelane/scripts/pyosys/synthesize.py')
DOCKER=['docker','run','--rm','--pull','never','--network','none',
        '--user',f'{os.getuid()}:{os.getgid()}','--cpus','3','--memory','5g','-e','HOME=/tmp']
PATCHES={
    'before_fence':['before_fence'],
    'fence_only':['fence_only'],
    'other_guard':['other_guard'],
    'choice1':['choice1'],
    'choice2':['choice2'],
    'choice4':['choice4'],
    'before_link':['before_link'],
    'corrected_pair':['early','mux'],
    'corrected_four':['early','mux'],
    'limit':['limit','mux'],
    'parallel':['mux'],
    'predecode':['page'],
}
PARAMS={
    'alu':['TWO_CYCLE_ALU'],
    'compare':['TWO_CYCLE_COMPARE'],
    'both':['TWO_CYCLE_ALU','TWO_CYCLE_COMPARE'],
    'barrel':['BARREL_SHIFTER'],
}


def prepare(row,run,reference):
    name=row['variant']
    source=reference if name=='release' else ROOT
    rtl=run/'src'
    rtl.mkdir(parents=True)
    assert digest(source/'src/map.abc')==digest(ROOT/'src/map.abc')
    shutil.copyfile(source/'src/map.abc',rtl/'map.abc')
    for path in sorted((source/'src').glob('*.v')):
        shutil.copyfile(path,rtl/path.name)
    for patch in PATCHES.get(name,[]):
        target=rtl/('ppe_engine.v' if patch in ['early','limit'] else 'owned.v')
        if patch.startswith('choice') or patch in {'before_link','before_fence','fence_only','other_guard'}:
            target=rtl/'picorv32.v'
        subprocess.run(['patch','--batch','--fuzz=0','-s',target,HERE/(patch+'.diff')],check=True)
    owned=rtl/'owned.v'
    text=owned.read_text()
    if name in ['corrected_pair','optimized_pair']:
        text=text.replace(".ENHANCED(1'b1)",'.ENHANCED(i < 2)')
    if name in PARAMS:
        extra=''.join(',.'+p+'(1)' for p in PARAMS[name])
        text=text.replace('.ENABLE_COUNTERS64(0)) cpu(','.ENABLE_COUNTERS64(0)'+extra+') cpu(')
    owned.write_text(text)
    hashes={p.name:digest(p) for p in sorted(rtl.glob('*.v'))}
    assert len(hashes)==11
    assert hashlib.sha256(json.dumps(hashes,sort_keys=True).encode()).hexdigest()==row['rtl_sha256'],name
    (run/'sources.json').write_text(json.dumps(hashes,indent=2)+'\n')
    print(name,'source match',flush=True)


def recount(row,folder,pdk):
    """Independently count the pinned writer's instances and sum Liberty areas."""
    lib=pdk/'ihp-sg13cmos5l/libs.ref/sg13cmos5l_stdcell/lib/sg13cmos5l_stdcell_typ_1p20V_25C.lib'
    assert digest(lib)=='34163f3e7de9f854afac57332ba06f1739b78e7ac35660a8a5ddd39c570124ad'
    areas={k:Decimal(v) for k,v in re.findall(
        r'^  cell \((\w+)\) \{\n    area : ([0-9.]+);',lib.read_text(),re.M)}
    # The pinned synthesizer emits exactly one instance declaration per line.
    instances=Counter(re.findall(r'^  ((?:sg13cmos5l_|RM_)\w+) ',
                                 (folder/PRODUCT).read_text(),re.M))
    stats=json.loads((folder/'reports/stat.json').read_text())['design']
    assert dict(instances)==stats['num_cells_by_type']
    assert {k:n for k,n in instances.items() if k.startswith('RM_')}=={
        'RM_IHPSG13_1P_1024x32_c2_bm_bist':1,
        'RM_IHPSG13_1P_512x32_c2_bm_bist':1,
        'RM_IHPSG13_1P_256x16_c2_bm_bist':4}
    assert sum(instances.values())==int(row['standard_cells'])+6
    assert instances['sg13cmos5l_dfrbpq_1']==int(row['ff'])
    total=sum(areas[k]*count for k,count in instances.items() if not k.startswith('RM_'))
    assert total==Decimal(str(row['area_um2'])),(row['variant'],total)


def synth(row,run,recipe,pdk):
    folder=run/STEP
    folder.mkdir(parents=True)
    for file in ['config.json','extra.json']:
        shutil.copyfile(recipe/file,folder/file)
    # Read the pinned driver directly, with the project's paths inside the container.
    cmd=DOCKER+['-v',f'{run}:{WORK}:rw','-v',f'{pdk}:{PDK}:ro','-w',WORK,IMAGE,
                'yosys','-y',DRIVER,'--','--config-in',WORK/STEP/'config.json',
                '--extra-in',WORK/STEP/'extra.json','--output',WORK/STEP/PRODUCT]
    with (run/'synth.log').open('w') as log:
        subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=600)
    metrics=json.loads((folder/'reports/stat.json').read_text())['design']
    terms=metrics['num_cells_by_type']
    assert sum(count for key,count in terms.items() if key.startswith('RM_'))==6
    assert terms['sg13cmos5l_dfrbpq_1']==int(row['ff'])
    assert metrics['num_cells']-6==int(row['standard_cells'])
    assert abs(metrics['area']-float(row['area_um2']))<0.0001
    assert digest(folder/PRODUCT)==row['netlist_sha256'],row['variant']
    recount(row,folder,pdk)
    print(row['variant'],'PASS netlist, flops and mapped area',row['area_um2'],flush=True)


def main():
    if not __debug__:
        raise SystemExit('Assertions required')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('output',type=Path,help='a new folder')
    p.add_argument('--reference',type=Path,help='31c4024 checkout to reproduce the original release too')
    p.add_argument('--synthesis',type=Path,help='trusted TT 06-yosys-synthesis directory, omit to check sources only')
    p.add_argument('--variant',action='append',help='repeat to limit variants')
    a=p.parse_args()
    with (ROOT/'evidence/v10/frontend/synthesis.csv').open() as fp:
        rows=list(csv.DictReader(fp))
    if not a.reference:
        rows=[r for r in rows if r['variant']!='release']
    if a.variant:
        rows=[r for r in rows if r['variant'] in a.variant]
        assert {r['variant'] for r in rows}==set(a.variant)
    dest=a.output.resolve()
    dest.mkdir()
    for row in rows:
        prepare(row,dest/row['variant'],a.reference)
    if a.synthesis:
        pdk=Path(os.environ['PDK_ROOT']).resolve()
        assert (pdk/'ihp-sg13cmos5l/libs.ref').is_dir()
        assert hashlib.sha256(subprocess.check_output(DOCKER+[IMAGE,'cat',DRIVER])).hexdigest()==SYNTH
        for row in rows:
            synth(row,dest/row['variant'],a.synthesis.resolve(),pdk)


if __name__=='__main__':
    main()
