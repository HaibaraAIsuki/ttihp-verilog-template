# SPDX-License-Identifier: Apache-2.0
"""Universal 32-bit iteration proof for the scratch-testing image after FIRE."""
from functools import cache
import hashlib
import itertools

N = 3235
X = 2
# Relative to the fetch of the ANDI at 0x6a0. Each instruction is read once.
FETCH = {offset:0x6a0+4*i for i,offset in enumerate((0,4,8,14,18,25,32,36))}
STORE, LOAD = 21, 28
PERIOD = 40


def word(val, size=32):
    assert 0 <= val < 1<<size
    return tuple((val>>i)&1 for i in range(size))


class Diagram:
    """A decision diagram with trit terminals. Only the iteration index is symbolic.

    At each index value a terminal denotes {0}, {1} or {0,1}. Dropping
    correlation between two varying inputs is conservative. Splitting on
    one bit of the index at a time preserves correlation through the store,
    load, branch and increment. No cut on the value of the index is used.
    """
    def __init__(self):
        self.nodes = [(32,None,None)]*3
        self.unique = {}
        self.variables = tuple(self.node(i,0,1) for i in range(32))

    def node(self, bit, lo, hi):
        if lo==hi:
            return lo
        assert bit < min(self.nodes[lo][0],self.nodes[hi][0])
        key = (bit,lo,hi)
        if key not in self.unique:
            self.unique[key]=len(self.nodes)
            self.nodes.append(key)
        return self.unique[key]

    def gate(self, table):
        @cache
        def apply(*args):
            if not args or max(args)<=X:
                return table[args]
            test = min(self.nodes[a][0] for a in args)
            def cofactor(branch):
                return apply(*(self.nodes[a][branch] if self.nodes[a][0]==test else a for a in args))
            return self.node(test,cofactor(1),cofactor(2))
        return apply

    def following(self):
        # Independent ripple increment specification. The last carry is
        # deliberately dropped because the C counter is unsigned.
        pairs=list(itertools.product((0,1),repeat=2))
        xor=self.gate({k:k[0]^k[1] for k in pairs})
        both=self.gate({k:k[0]&k[1] for k in pairs})
        carry=1
        result=[]
        for bit in self.variables:
            result.append(xor(bit,carry))
            carry=both(bit,carry)
        return tuple(result)


def network(path, diagram):
    with path.open() as f:
        def row():
            return tuple(map(int,next(f).split()))
        nets,sources,ops,types=row()
        assert sources==N and ops+N==nets
        ports=row()
        gates=[]
        for i in range(types):
            n,s = next(f).split()
            cells = dict(zip(itertools.product(range(3),repeat=int(n)),map(int,s),strict=True))
            gates.append(diagram.gate(cells))
        logic=[]
        for j in range(N,nets):
            t,*args=row()
            logic.append((j,gates[t],tuple(args)))
        regs=[[],[]]
        for _ in range(3088):
            edge,_,q,d=row()
            regs[edge].append((q,d))
        rams={}
        for _ in range(6):
            a,w,men,wen,ren,*pins=row()
            assert len(pins)==a+3*w
            if a>=9:
                assert w==32 and a not in rams
                rams[a]=(men,wen,ren,pins[:a],pins[a:a+32],pins[-64:-32],pins[-32:])
        assert not f.read().strip()
    return ports,logic,regs,rams


def prove(folder, start, program, counter, *, corrupt=False):
    assert len(start)==N and set(start)<={0,1,X}
    assert len(program)==4096*8 and set(program)<={0,1}
    engine=Diagram()
    ports,logic,regs,rams=network(folder/'machine.txt',engine)
    control=[list(map(int,s.split())) for s in (folder/'observer.txt').read_text().splitlines()]
    assert list(map(len,control))==[1,1,1,1,2,2,2,4,4,32]
    assert start[ports[1]]==start[ports[2]]==1 and start[ports[0]]==0
    assert set(counter)<={q for q,d in regs[0]} and len(set(counter))==len(counter)==32
    kept={q for group in regs for q,d in group}|set(rams[10][-1])
    assert len(kept)==3120
    free=set(range(N))-kept-set(ports[:3])
    assert len(free)==112  # 16 inputs, 64 private and 32 scratch data bits.
    def project(key):
        state=list(key)
        for k in free:
            state[k]=X
        return state

    def advance(key, index, first, size):
        # Forget scratch contents and its output on entry. The witness for
        # the next read is the most recent complete write at the same address.
        bits=list(key)+[X]*len(logic)
        def settle():
            for q,gate,inputs in logic:
                bits[q]=gate(*(bits[i] for i in inputs))
        def read(pins):
            return tuple(bits[i] if i<N else i-N for i in pins)
        def expect(row, n=0):
            assert read(control[row])==word(n,len(control[row])),(step,row,read(control[row]))
        stored=None
        addr=(0,0)+index[:9]+(0,1)+(0,)*19
        assert len(addr)==32
        for step in range(first,first+size):
            settle()
            for k in (0,1,2):
                expect(k,1)
            for k in (3,4,7):
                expect(k)
            issue=step in FETCH or step in (STORE,LOAD)
            assert read(control[5]) in (word(0,2),word(1,2))
            assert read(control[6]) in (word(0,2),word(1,2))
            assert bool(bits[control[5][0]] and not bits[control[6][0]])==issue,("issue",step)
            if issue:
                expect(8,15 if step==STORE else 0)
                want=word(FETCH[step]) if step in FETCH else addr
                assert read(control[9])==want,(step,read(control[9]),want)
            rising=[(q,bits[d]) for q,d in regs[0]]
            for a,(men,wen,ren,ad,di,bm,do) in rams.items():
                access=step in FETCH if a==10 else step in (STORE,LOAD)
                assert bits[men]==int(access),(a,step,bits[men])
                if not access:
                    continue
                write=step==STORE
                assert bits[wen]==int(write) and bits[ren]==int(not write)
                assert tuple(bits[i] for i in ad)==want[2:2+a]
                if write:
                    assert a==9 and all(bits[i]==1 for i in bm)
                    assert tuple(bits[i] for i in di)==index
                    stored=(want,index)
                else:
                    if a==10:
                        n=8*FETCH[step]
                        data=program[n:n+32]
                    else:
                        assert stored==(want,index) and step==LOAD
                        data=stored[1]
                        if corrupt and first==-3:
                            assert data[0]==1
                            data=(0,)+data[1:]
                    rising.extend(zip(do,data,strict=True))
            for q,b in rising:
                bits[q]=b
            # Forget every external input and every unmodelled memory
            # response. The second evaluation includes the full fall cone.
            settle()
            falling=[(q,bits[d]) for q,d in regs[1]]
            for q,b in falling:
                bits[q]=b
        assert stored==(addr,index)
        return project(bits[:N])

    # The first three clocks finish the launch and prepare the loop. The
    # first concrete iteration establishes the inductive boundary at +43.
    prefix=advance(project(start),word(1),-3,43)
    assert tuple(prefix[k] for k in counter)==word(2)
    for k,i in zip(counter,engine.variables,strict=True):
        prefix[k]=i
    invariant=prefix[:]
    fixed=kept-set(counter)
    relaxed=[]
    for iteration in range(16):
        end=advance(invariant,engine.variables,0,PERIOD)
        assert tuple(end[k] for k in counter)==engine.following()
        delta={k for k in fixed if invariant[k]!=X and invariant[k]!=end[k]}
        if not delta:
            break
        relaxed.append(len(delta))
        for k in delta:
            invariant[k]=X
    else:
        raise AssertionError('induction not closed')
    # Recheck inclusion in both directions needed by the proof. All
    # unconstrained non-counter bits denote independent choices.
    assert all(invariant[k]==X or invariant[k]==prefix[k]==end[k] for k in fixed)
    for k in counter:
        invariant[k]=X
    state=bytes(invariant)
    assert set(state)<={0,1,X}
    known=sum(state[i]!=X for i in fixed)
    return dict(start='all_running_sample',prefix=43,period=PERIOD,counter_bits=len(counter),
                store_offset=STORE,load_offset=LOAD,fetches=len(FETCH),fixed_non_counter=known,
                relaxed=relaxed,nodes=len(engine.nodes),mask=hashlib.sha256(state).hexdigest(),
                start_sha256=hashlib.sha256(start).hexdigest(),program=hashlib.sha256(program).hexdigest()),state
