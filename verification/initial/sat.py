# SPDX-License-Identifier: Apache-2.0
"""Check a proposed scratch-loop invariant with independent binary SAT encodings."""
import hashlib
import itertools
import subprocess

N = 3235


def neg(x):
    return 1-x if x in (0,1) else -x


class Formula:
    """Signed literals. The special constants zero and one are never SAT variables."""
    def __init__(self):
        self.next=2
        self.cache={}
        self.and_nodes={}
        self.errors=[]

    def input(self):
        self.next+=1
        return self.next-1

    def land(self,a,b):
        if a==0 or b==0 or a==neg(b):
            return 0
        if a==1 or a==b:
            return b
        if b==1:
            return a
        if a>b:
            a,b=b,a
        key=(a,b)
        if key not in self.cache:
            n=self.input()
            self.cache[key]=n
            self.and_nodes[n]=key
        return self.cache[key]

    def mux(self,s,a,b):
        if s==0 or a==b:
            return a
        if s==1:
            return b
        return neg(self.land(neg(self.land(neg(s),a)),neg(self.land(s,b))))

    def lut(self,table):
        if len(set(table))==1:
            v=table[0]
            return lambda args:v
        half=len(table)//2
        lo,hi=self.lut(table[:half]),self.lut(table[half:])
        index=-(len(table).bit_length()-1)
        def select(args):
            s=args[index]
            if s==0:
                return lo(args)
            if s==1:
                return hi(args)
            return self.mux(s,lo(args),hi(args))
        return select

    def equal(self,a,b):
        self.errors.append(self.mux(a,b,neg(b)))

    def cnf(self,tests):
        failures=set(tests)-{0}
        assert 1 not in failures and all(abs(x)>1 for x in failures)
        needed={abs(x) for x in failures}
        for k,(a,b) in reversed(self.and_nodes.items()):
            if k in needed:
                needed.update((abs(a),abs(b)))
        renumber={k:j for j,k in enumerate(sorted(needed),1)}
        def translate(x):
            return renumber[x] if x>0 else -renumber[-x]
        clauses=[]
        for k in sorted(needed):
            if k in self.and_nodes:
                a,b=map(translate,self.and_nodes[k])
                c=translate(k)
                clauses.extend([f'{a} {-c} 0',f'{b} {-c} 0',f'{-a} {-b} {c} 0'])
        clauses.append(' '.join(str(translate(v)) for v in sorted(failures))+' 0')
        header=f'p cnf {len(needed)} {len(clauses)}'
        return ('\n'.join([header]+clauses)+'\n').encode(),len(needed),len(clauses),translate


def bits(val,width=32):
    return [(val>>k)&1 for k in range(width)]


def build(folder,mask,initial,rom,x17):
    f=Formula()
    with (folder/'machine.txt').open() as stream:
        def row():
            return list(map(int,next(stream).split()))
        size,ns,no,nt=row()
        assert ns==N and size==ns+no
        pins=row()
        maps=[]
        # Use only ordinary binary inputs, independent of the lifted
        # treatment of unknowns in the state-set evaluator.
        for _ in range(nt):
            n,table=next(stream).split()
            ordinary=[]
            for assignment in itertools.product('01',repeat=int(n)):
                ordinary.append(int(table[int('0'+''.join(assignment),3)]))
            assert set(ordinary)<={0,1}
            maps.append(f.lut(ordinary))
        gates=[]
        for q in range(ns,size):
            idx,*sources=row()
            gates.append((q,maps[idx],sources))
        ff=[[],[]]
        for _ in range(3088):
            edge,_,q,d=row()
            ff[edge].append((q,d))
        ram={}
        for _ in range(6):
            ab,w,en,wr,rd,*data=row()
            if ab>=9:
                assert w==32 and ab not in ram
                ram[ab]=([en,wr,rd],data[:ab],data[ab:ab+w],data[ab+w:ab+2*w],data[-w:])
        assert not stream.read().strip()
    keys=[list(map(int,s.split())) for s in (folder/'observer.txt').read_text().splitlines()]
    stable={q for group in ff for q,d in group}|set(ram[10][4])
    free=set(range(N))-stable-set(pins[:3])
    assert len(free)==112 and set(x17)<=stable and len(set(x17))==32
    assert all(mask[i]==2 for i in free|set(x17))
    assert [mask[k] for k in pins[:3]]==[0,1,1]
    assert [initial[k] for k in pins[:3]]==[0,1,1]
    # The CPU consumes registered scratch data one edge after a read.
    # Start it unconstrained, then hold it until the next enabled read.
    # Private RAM response bits and pad data stay free on every edge.
    external=free-set(ram[9][4])
    assert len(external)==80
    signals=[f.input() if b==2 or i in free else b for i,b in enumerate(initial)]+[None]*len(gates)
    def observe(row):
        return [signals[v] if v<N else v-N for v in row]
    def check(left,right):
        for a,b in zip(left,right,strict=True):
            f.equal(a,b)
    first=initial!=mask
    counter=[signals[v] for v in x17]
    if first:
        check(counter,bits(1))
    expected=[]
    carry=1
    for x in counter:
        expected.append(f.mux(carry,x,neg(x)))
        carry=f.land(carry,x)
    # At index 0xffffffff the carry is high. In the control query check
    # whether an incorrect saturating (non-wrapping) counter is observable.
    access_address=[0,0]+counter[:9]+[0,1]+[0]*19
    fetches=dict(zip((0,4,8,14,18,25,32,36),range(1696,1728,4),strict=True))
    def settle():
        for i in sorted(external):
            signals[i]=f.input()
        for dst,lut,src in gates:
            signals[dst]=lut([signals[i] for i in src])
    def clock(edge):
        new=[(q,signals[d]) for q,d in ff[edge]]
        for q,data in new:
            signals[q]=data
    last=None
    for t in range(-3 if first else 0,40):
        settle()
        for idx,want in ((0,1),(1,1),(2,1),(3,0),(4,0),(7,0)):
            check(observe(keys[idx]),bits(want,len(keys[idx])))
        valid,ack=observe(keys[5]),observe(keys[6])
        check([valid[1],ack[1]],[0,0])
        request=t in fetches or t in (21,28)
        f.equal(f.land(valid[0],neg(ack[0])),int(request))
        if request:
            addr=observe(keys[9])
            check(addr,bits(fetches[t]) if t in fetches else access_address)
            check(observe(keys[8]),[int(t==21)]*4)
        memory=[]
        for ab,(enable,address,din,be,dout) in ram.items():
            active=t in fetches if ab==10 else t in (21,28)
            f.equal(signals[enable[0]],int(active))
            if not active:
                continue
            check([signals[v] for v in enable[1:]],[int(t==21),int(t!=21)])
            check([signals[v] for v in address],addr[2:ab+2])
            if t==21:
                last=([signals[v] for v in address],[signals[v] for v in din])
                check(last[1],counter)
                check([signals[v] for v in be],[1]*32)
            elif t==28:
                check([signals[v] for v in address],last[0])
                memory.extend(zip(dout,last[1],strict=True))
            else:
                pos=8*fetches[t]
                memory.extend(zip(dout,rom[pos:pos+32],strict=True))
        clock(0)
        for q,data in memory:
            signals[q]=data
        settle()
        clock(1)
    for v in sorted(stable):
        if mask[v]!=2:
            f.equal(signals[v],mask[v])
    common=len(f.errors)
    final=[signals[v] for v in x17]
    check(final,expected)
    original=f.errors[:]
    f.errors=f.errors[:common]
    check(final,[f.mux(carry,v,1) for v in expected])
    return f,counter,original,f.errors


def verify(folder,mask,start,rom,x17):
    answer={}
    for phase,initial in [('entry',start),('step',mask)]:
        assert len(initial)==N and set(initial)<={0,1,2} and start!=mask
        f,counter,ordinary,saturating=build(folder,mask,initial,rom,x17)
        for mutate in ([False,True] if phase=='step' else [False]):
            key='wrap' if mutate else phase
            data,nvar,nclause,number=f.cnf(saturating if mutate else ordinary)
            path=folder/('scratch-'+key+'.cnf')
            path.write_bytes(data)
            for tool,verdict in [('z3','s SATISFIABLE' if mutate else 's UNSATISFIABLE'),
                                 ('yices-sat','sat' if mutate else 'unsat')]:
                result=subprocess.run([tool,str(path)],text=True,stdout=subprocess.PIPE,
                                      stderr=subprocess.STDOUT,timeout=300)
                assert result.returncode==0 and result.stdout.splitlines()[0]==verdict,result.stdout[:200]
                if mutate and tool=='z3':
                    model={int(v) for line in result.stdout.splitlines() if line.startswith('v ')
                           for v in line.split()[1:]}
                    assert all(number(k) in model for k in counter)
                (folder/f'{tool}-{key}.txt').write_text(result.stdout)
            answer[key]=dict(obligations=len(f.errors),variables=nvar,clauses=nclause,
                             sha256=hashlib.sha256(data).hexdigest(),verdict=verdict)
            if mutate:
                answer[key]['saturating_at']='ffffffff'
            print('PASS',key,len(f.errors),'predicates',nvar,'variables',nclause,'clauses',verdict,flush=True)
    return answer
