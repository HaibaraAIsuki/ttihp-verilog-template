#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check stored bindings. Optionally rerun all state-set and SAT jobs without an EDA build."""
import argparse
import hashlib
import itertools
import json
import lzma
from pathlib import Path
import runpy
import tempfile

HERE=Path(__file__).resolve().parent
R=runpy.run_path(str(HERE/'run.py'))
ROOT,E,sha,load=[R[k] for k in ('ROOT','EVIDENCE','sha','load')]
MODES=('compatible','reprogrammed','matched','expanded','wait-matched','wait-expanded')
WORK={m+'-'+p for m,p in itertools.product(MODES,('peak','reserve'))}
CASES=WORK|{'monitor','common'}


def unpack(source):
    report=load(source/'summary.json')
    assert sha(source/'replay.json.xz')==report['replay']
    assert sha(source/'wait-expanded-peak.xz')==report['orbit']
    bundle=json.loads(lzma.decompress((source/'replay.json.xz').read_bytes()))
    machine=bundle['machine'].encode()
    assert hashlib.sha256(machine).hexdigest()==report['network']
    assert set(bundle['traces'])==set(report['cases'])==CASES
    for key,row in bundle['traces'].items():
        assert hashlib.sha256(row['vectors'].encode()).hexdigest()==report['cases'][key]['vectors']
        assert len(row['vectors'].splitlines())==report['cases'][key]['samples']
    assert sum(r['samples'] for r in report['cases'].values())==report['samples']==1137899
    assert report['samples']*24==report['observed_bits']==27309576
    assert report['machine']['storage_bits']==68752
    orbit=lzma.decompress((source/'wait-expanded-peak.xz').read_bytes())
    quiet=report['cases']['wait-expanded-peak']['induction']
    assert hashlib.sha256(orbit).hexdigest()==quiet['orbit']
    assert quiet['prefix']==12 and quiet['period']==116 and quiet['obligations']==399360
    state=3235
    assert len(orbit)==state*129 and orbit[-state:]==orbit[12*state:13*state]
    proof=report['cases']['expanded-peak']['induction']
    assert proof['prefix']==43 and proof['period']==40 and proof['counter_bits']==32
    assert proof['corrupt_bit_0_detected_at']==35
    assert [proof['binary'][k]['verdict'] for k in ('entry','step','wrap')]==['unsat','unsat','sat']
    assert proof['binary']['wrap']['saturating_at']=='ffffffff'
    assert set(report['negative'])=={'omission','unconstrained_input','scratch'}
    return report,bundle


def bindings(report,bundle):
    for k,h in report['sources'].items():
        assert sha(ROOT/k)==h,k
    models=E/'netlist/physical.json'
    meta=load(models)['optimized']
    assert sha(models)==report['models']==load(E/'netlist/cec/proof.json')['models']
    assert meta==report['machine']['netlist']
    layout=E/'physical/selected'
    views=load(layout/'layout.json')['views']
    assert views['nl']==meta['netlist_sha256']
    assert meta['def_sha256'] in load(layout/'original.json').values()
    lines=report['boundary']
    a=lines['expanded-peak']
    assert a==lines['wait-expanded-peak']
    assert (a['go_sample'],a['all_running_sample'],a['boundary_sample'])==(8209,18126,18157)
    assert (a['requests'],a['mmio'],a['contract_fields'],a['unique_source_bits'])==(2819,1070,147,629)
    assert a['private_bits']==16384 and a['rtl_half_step']==2194
    assert a['netlist']==meta['netlist_sha256']
    assert a['primitive']==load(E/'netlist/capture/replay.json')['outputs']['primitive.json']
    assert a['synthesis']==load(E/'netlist/cec/proof.json')['physical_bridge']['synthesis_json_sha256']
    assert report['cases']['monitor']['vectors']==load(E/'propagation/mapped.json')['input']
    assert report['cases']['common']['vectors']==load(E/'propagation/common.json')['v10']['vectors']
    for name in WORK:
        target=(layout/'idle'/(name[5:]+'-8-typ.json') if name.startswith('wait-')
                else layout/'activity'/(name+'-typ.json'))
        ref=load(target)['workload']
        assert ref==bundle['traces'][name]['workload'] and ref['vectors']==report['cases'][name]['vectors']
    print('PASS 14 fixed sequences, physical netlist, both CPU loop records and service boundary')


def replay(work,report,bundle):
    # Only use known names to write files. Recreate the boot stream from
    # the actual pin vectors, including the four CRC symbols.
    monitor,common,activity,wait=[work/x for x in ('monitor','common','activity','wait')]
    for name in sorted(CASES):
        quiet=name.startswith('wait-')
        t=(work/name if name not in WORK else wait/name[5:] if quiet else activity/name)
        t.mkdir(parents=True)
        row=bundle['traces'][name]
        (t/'vectors.hex').write_text(row['vectors'])
        if name not in WORK:
            continue
        (t/'workload.json').write_text(json.dumps(row['workload']))
        boot=bytes((int(line,16)>>32)&255 for line in row['vectors'].splitlines()[12:8208])
        path=(t/'wait.boot' if quiet else t/'pair/enh2.boot' if name.startswith('compatible-')
              else t/'fast/enh4.boot')
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(boot)
        assert sha(path)==row['workload']['boot']
        if name in ('wait-expanded-peak','expanded-peak'):
            (t/('wait.bin' if quiet else 'fast/host.bin')).write_bytes(bytes.fromhex(row['program']))
    (work/'machine.txt').write_text(bundle['machine'])
    b=report['boundary']['expanded-peak']
    link={'synthesis_json_sha256':b['synthesis']}
    cases,bad,boundary,_=R['replay'](work,bundle['fields'].__getitem__,report['machine']['netlist'],
                                    link,b['primitive'],monitor,common,activity,wait)
    assert sha(work/'observer.txt')==report['observer']
    # Installation banners may differ. The solver decisions, query hashes,
    # counterexample and observation values must still match exactly.
    proofs=[c['expanded-peak']['induction'] for c in (cases,report['cases'])]
    for d in proofs:
        print('solver versions',d.pop('solvers'))
    assert cases==report['cases'] and bad==report['negative'] and boundary==report['boundary']
    print('PASS independent replay of the stored circuit plan, vectors and contracts')


def main():
    if not __debug__:
        raise SystemExit('Enable assertions.')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--replay',action='store_true')
    args=p.parse_args()
    record,bundle=unpack(E/'initial')
    bindings(record,bundle)
    if args.replay:
        with tempfile.TemporaryDirectory() as temp:
            replay(Path(temp),record,bundle)


if __name__=='__main__':
    main()
