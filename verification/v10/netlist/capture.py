#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Record intermediate networks without changing the production Pyosys process.

Use an existing 06-yosys-synthesis directory from the pinned TT build. Recreate
the exact input paths and rerun synthesis in a fresh directory. No previously
written output is copied. Fail unless both products match byte for byte.
"""
from pathlib import Path
import argparse
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess

IMAGE = 'ghcr.io/librelane/librelane@sha256:7ef59cbef9f3285e519f94ae394147614e0cdf10c65f0b9635d98be2860e0830'
SYNTH = 'bc57124c06bcdd7aab709ea2a02121ea0339222930ec355bf148c85260bdc088'
REVISION = 'e73adb4045731ddec21634146d536380057f6a26'
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PRODUCT = 'tt_um_haibara_ppe1_cplus.nl.v'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def instrument(script):
    # Writing JSON can re-order the live design. Fork a read-only copy of
    # Pyosys at each boundary and resume the original parent after the dump.
    for anchor, name in [('    abc_pass = ["abc"]', 'primitive'),
                         ('    d.run_pass("dfflibmap",', 'legal'),
                         ('        d.run_pass(*abc_pass)', 'dff')]:
        assert script.count(anchor) == 1, anchor
        lines = ['child = os.fork()', 'if child == 0:',
                 f'    d.run_pass("write_json", "/outputs/{name}.json")',
                 '    os._exit(0)', 'assert os.waitpid(child, 0) == (child, 0)']
        pad = anchor[:len(anchor)-len(anchor.lstrip())]
        script = script.replace(anchor, ''.join(pad+s+'\n' for s in lines)+anchor)
    # This is immediately after flatten. The fork only expands behavioral
    # arrays into individual FFs and removes unused logic. Technology
    # mapping, FSM recoding and the production memory pipeline follow later.
    anchor = '    d.run_pass("opt_expr")  # Optimize expressions again'
    assert script.count(anchor) == 1
    extra = """    child = os.fork()
    if child == 0:
        d.run_pass("memory_collect")
        d.run_pass("memory_map")
        d.run_pass("opt_clean")
        d.run_pass("write_json", "/outputs/word.json")
        os._exit(0)
    assert os.waitpid(child, 0) == (child, 0)
"""
    return script.replace(anchor, extra+anchor)


def main():
    assert __debug__
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ['synthesis', 'pdk_root', 'result']:
        parser.add_argument(name, type=lambda p: Path(p).resolve())
    args = parser.parse_args()
    step, pdk, out = args.synthesis, args.pdk_root, args.result
    assert (pdk/'ihp-sg13cmos5l/libs.ref').is_dir()
    command = shlex.split((step/'COMMANDS').read_text())
    assert command[:2] == ['yosys', '-y'] and len(command) == 10
    script = command[2]
    assert re.fullmatch(r'/nix/store/[\w./+-]+/librelane/scripts/pyosys/synthesize.py', script)
    product = Path(command[-1])
    root = product.parents[3]
    location = product.parent.relative_to(root)
    assert str(location) == 'runs/wokwi/06-yosys-synthesis'
    assert root.is_absolute() and re.fullmatch(r'/[\w/-]+', str(root))
    assert command[3:] == ['--', '--config-in', str(product.parent/'config.json'),
                            '--extra-in', str(product.parent/'extra.json'), '--output', str(product.parent/PRODUCT)]
    tech = json.loads((step/'extra.json').read_text())['blackbox_models'][0]
    lib = tech.split('/ihp-sg13cmos5l/libs.ref/')[0]
    assert lib.endswith('/'+REVISION) and lib == "/home/runner/.ciel/ciel/ihp-sg13/versions/"+REVISION
    out.mkdir()
    job = out/'work'
    dest = job/location
    dest.mkdir(parents=True)
    shutil.copytree(ROOT/'src', job/'src')
    for name in ['config.json', 'extra.json']:
        shutil.copyfile(step/name, dest/name)
    docker = ['docker', 'run', '--rm', '--pull', 'never', '--network', 'none',
              '--user', f'{os.getuid()}:{os.getgid()}', '--cpus', '4', '--memory', '6g', '-e', 'HOME=/tmp']
    source = subprocess.check_output(docker+[IMAGE, 'cat', script])
    assert hashlib.sha256(source).hexdigest() == SYNTH
    modified = out/'instrumented.py'
    modified.write_text(instrument(source.decode()))
    inputs = {str(p.relative_to(job)): digest(p) for p in sorted(job.rglob('*')) if p.is_file()}
    replay = docker+['-v', f'{job}:{root}:rw', '-v', f'{pdk}:{lib}:ro',
                     '-v', f'{modified}:{script}:ro', '-v', f'{out}:/outputs:rw',
                     '-w', str(root), IMAGE]+command
    with (out/'replay.log').open('w') as log:
        subprocess.run(replay, stdout=log, stderr=subprocess.STDOUT, check=True)
    assert all(digest(job/p) == h for p,h in inputs.items())
    hashes = {}
    for name in (PRODUCT, PRODUCT+'.json'):
        hashes[name] = digest(dest/name)
        assert hashes[name] == digest(step/name), name
    for name in ['word.json', 'primitive.json', 'legal.json', 'dff.json']:
        hashes[name] = digest(out/name)
    evidence = dict(inputs=inputs, image=IMAGE, driver=SYNTH, revision=REVISION,
                    instrumented=digest(modified), command=command, outputs=hashes)
    (out/'replay.json').write_text(json.dumps(evidence, indent=2, sort_keys=True)+'\n')
    print('PASS synthesis replay', hashes[PRODUCT])


if __name__ == '__main__':
    main()
