# SPDX-License-Identifier: Apache-2.0
"""Make a btorsim witness count only if its predicate holds at frame 712."""
import hashlib
from pathlib import Path
import random
import re
import subprocess
import tempfile


def guard(model, expected_bad):
    # Replace the one bad statement. No input, original state, initializer
    # or transition may change. The new ten-bit counter cannot wrap by 712.
    assert model.splitlines()[1]=='1 sort bitvec 1'
    marker,=re.finditer(r'^(\d+) bad (\d+)$', model, re.M)
    assert not re.search(r'^\d',model[marker.end():],re.M)
    idx, arg=map(int,marker.groups())
    extra=f"""{idx} sort bitvec 10
{idx+1} const {idx} 0000000000
{idx+2} const {idx} 0000000001
{idx+3} const {idx} {712:010b}
{idx+4} state {idx} window
{idx+5} init {idx} {idx+4} {idx+1}
{idx+6} add {idx} {idx+4} {idx+2}
{idx+7} next {idx} {idx+4} {idx+6}
{idx+8} eq 1 {idx+4} {idx+3}
{idx+9} not 1 {arg}
{idx+10} and 1 {idx+8} {arg if expected_bad else idx+9}
{idx+11} bad {idx+10}
"""
    return model[:marker.start()]+extra


def concrete(model, raw, seed):
    # Select one fully specified test, including all unconstrained state,
    # new inputs at each frame and all registers without next assignments.
    rng=random.Random(seed)
    output=['sat','b0']
    nodes=[v.split(';')[0].split() for v in model.splitlines() if v and v[0].isdigit()]
    width={z[0]:int(z[3]) for z in nodes if z[1]=='sort'}
    states=[(v[0],width[v[2]]) for v in nodes if v[1]=='state']
    inputs=[width[v[2]] for v in nodes if v[1]=='input']
    init={v[3] for v in nodes if v[1]=='init'}
    nxt={v[3] for v in nodes if v[1]=='next'}
    assert len(states)==331 and len(inputs)==76
    packet_width,=[w for i,w in states if w in (280,408)]
    assert 0<=raw<1<<packet_width
    for t in range(713):
        output.append(f'#{t}')
        for k,(i,w) in enumerate(states):
            if i not in (init if not t else nxt):
                value=raw if w==packet_width else rng.getrandbits(w)
                output.append(f'{k} {value:0{w}b}')
        output.append(f'@{t}')
        for k,w in enumerate(inputs):
            output.append(f'{k} {rng.getrandbits(w):0{w}b}')
    return '\n'.join(output+['.',''])


def verify(model, trace, expected_bad):
    assert trace.startswith('sat\nb0\n#0\n')
    assert re.findall(r'^@(\d+)$',trace,re.M)==list(map(str,range(713)))
    with tempfile.TemporaryDirectory() as dest:
        root=Path(dest)
        (root/'trace').write_text(trace)
        for expected in (expected_bad,not expected_bad):
            (root/'terminal.btor').write_text(guard(model,expected))
            result=subprocess.run(['btorsim','-c','terminal.btor','trace'],cwd=root,
                                  text=True,capture_output=True)
            if expected==expected_bad:
                assert result.returncode==0 and not result.stderr
            else:
                assert result.returncode==1 and re.fullmatch(
                    r"\*\*\* 'btorsim' error: claimed bad state property 'b0' id \d+ not reached\n",
                    result.stderr), result
    return dict(frame=712, bad=expected_bad, converse_rejected=True,
                trace=hashlib.sha256(trace.encode()).hexdigest())
