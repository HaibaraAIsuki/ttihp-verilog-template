# SPDX-License-Identifier: Apache-2.0
"""Check a recurring set of states independently of the C++ step evaluator."""
import hashlib
import itertools
from pathlib import Path

N = 3235
X = 2


def parse(plan):
    with plan.open() as f:
        def row():
            return list(map(int,next(f).split()))
        nets, sources, ops, types = row()
        assert sources == N and ops+N == nets
        pins = row()
        assert len(pins) == 43
        tables = []
        for _ in range(types):
            n, values = next(f).split()
            table = dict(zip(itertools.product(range(3),repeat=int(n)),map(int,values),strict=True))
            tables.append(table)
        gates = []
        for i in range(ops):
            t,*args = row()
            gates.append((N+i,tables[t],args))
        ff = {0:[],1:[]}
        for _ in range(3088):
            edge, _, q, d = row()
            ff[edge].append((q,d))
        for _ in range(6):
            a,w,men,wen,ren,*args = row()
            assert len(args)==a+3*w
            if a == 10:
                assert w==32
                program = (men,wen,ren,args[:a],args[-w:])
        assert not f.read().strip()
    return pins,gates,ff,program


def successors(key, gates, ff, ram, image):
    # No asynchronous reset fires in this uninterrupted interval. Re-evaluate
    # the complete combinational network before each edge, including the
    # falling edge, unlike the reduced D cones in machine.cpp.
    bits = list(key)+[X]*len(gates)
    def settle():
        for dst,table,args in gates:
            bits[dst]=table[tuple(bits[i] for i in args)]
    settle()
    men,wen,ren,addr,q = ram
    assert bits[men]==0 or bits[wen]==0
    if bits[men]!=0 and bits[ren]!=0:
        indices=[sum(b<<j for j,b in enumerate(row)) for row in
                 itertools.product(*[(0,1) if bits[i]==X else (bits[i],) for i in addr])]
        hold=bits[men]==X or bits[ren]==X
        q1=[]
        for j,k in enumerate(q):
            values={image[i*32+j] for i in indices}
            if hold:
                values.add(bits[k])
            q1.append(values.pop() if len(values)==1 else X)
    else:
        q1=[bits[k] for k in q]
    rising=[(k,bits[d]) for k,d in ff[0]]
    for k,b in rising+list(zip(q,q1,strict=True)):
        bits[k]=b
    settle()
    falling=[(k,bits[d]) for k,d in ff[1]]
    for k,b in falling:
        bits[k]=b
    return bits[:N]


def verify(folder, raw, prefix, period):
    pins,gates,ff,ram=parse(folder/'machine.txt')
    program=(folder/'program.bin').read_bytes()
    words=raw.read_bytes().ljust(4096,b'\xa5')
    assert len(words)==4096
    assert program==bytes((v>>j)&1 for v in words for j in range(8))
    trace=(folder/'orbit.bin').read_bytes()
    assert period>0 and prefix>=0 and len(trace)==N*(prefix+period+1)
    states=[trace[j:j+N] for j in range(0,len(trace),N)]
    assert states[-1]==states[prefix] and len(set(states[:-1]))==len(states)-1
    rows=[list(map(int,s.split())) for s in (folder/'observer.txt').read_text().splitlines()]
    assert list(map(len,rows))==[1,1,1,1,2,2,2,4,4,32]
    fixed={p for group in ff.values() for p,d in group}|set(ram[-1])
    assert len(fixed)==3120
    def included(state, expected):
        # States are products of sets. Ignored memories and I/O are always
        # unconstrained in the proof. Sample enable and reset remain high.
        assert all(b in (0,1,X) for b in expected)
        assert all(expected[i]==X or expected[i]==state[i] for i in fixed)
        assert expected[pins[0]]==0 and expected[pins[1]]==expected[pins[2]]==1
        assert all(expected[i]==X for i in set(range(N))-fixed-set(pins[:3]))
    with (folder/'steps.bin').open('rb') as f:
        f.seek(-N,2)
        start=f.read()
        assert start[pins[1]]==start[pins[2]]==1
        included(start,states[0])
    requests=0
    for i,state in enumerate(states[:-1]):
        def matches(field,want):
            return all((state[b] if b<N else b-N)==((want>>j)&1)
                       for j,b in enumerate(rows[field]))
        assert matches(0,1) and matches(1,1) and matches(2,1)
        assert matches(3,0) and matches(4,0) and matches(7,0)
        if not matches(5,0) and not matches(6,1):
            assert matches(8,0) and all((state[n] if n<N else n-N)==0 for n in rows[9][12:])
            requests+=int(i>=prefix)
        included(successors(state,gates,ff,ram,program),states[i+1])
    assert requests>0
    return dict(prefix=prefix,period=period,edges=2*(prefix+period),
                obligations=len(fixed)*(prefix+period),program_reads_per_period=requests,
                orbit=hashlib.sha256(trace).hexdigest(),program=hashlib.sha256(program).hexdigest())
