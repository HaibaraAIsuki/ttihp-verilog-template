"""Independent wire oracle using parity masks, direct fields and a published example."""
from functools import reduce
from operator import xor

def cks(v,flags=0):
    seed=0x52^flags^v
    masks=(3,12,48,192,85,170)
    return flags|sum(((seed&mask).bit_count()%2)<<i for i,mask in enumerate(masks))

def hart(body):
    return body+bytes([reduce(xor,body)])

def plan(role,rng):
    assert cks(0xa2)==0
    if role==17:
        tx=bytes([0xa2,cks(0xa2)])
        for i in range(7):
            gap=[1,10,5,3,2,7,8][i]
            val=([0x23,0x7f]+[rng.randrange(22,127) for _ in range(5)])[i]
            flags=[0,0x80,0x40,0xc0,0,0x80,0][i]
            rx=bytes([val,cks(val,flags)])
            errors=[('missing',b'',2),('late',rx,2),('too_early',rx,1),
                    ('bad_cks',bytes([val,rx[1]^1]),4),('bad_parity',rx,5),
                    ('bad_stop',rx,1),('truncated',rx[:1],2)]
            name,bad,rc=errors[i]
            out=[]
            if i==0:out.append(dict(kind='normal',tx=tx,rx=rx,gap=4,expect=bytes([0,val,flags,0,0])))
            out.append(dict(kind=name,tx=tx,rx=bad,gap={'too_early':0,'late':11}.get(name,gap),expect=bytes([rc,0,0,0,0])))
            out.append(dict(kind='recovery',tx=tx,rx=rx,gap=gap,expect=bytes([0,val,flags,0,0])))
            yield 2,out
    else:
        for i,addr in enumerate([0,15,1,7,4,3,11]):
            tx=b'\xff'*5+hart(bytes([2,0x80+addr,0,0]))
            preamble=[5,7,5,8,6,5,10][i]
            uid=bytes.fromhex('0b0a42') if not i else rng.getrandbits(24).to_bytes(3,'big')
            body=bytes([6,0x80+addr,0,14,0,0,254,22,133,7,5,2,11,8,2])+uid
            rx=b'\xff'*preamble+hart(body)
            if not i:assert rx[-1]==0xa7
            altered=bytearray(body)
            name=['checksum','bad_parity','short_preamble','status','wrong_address','wrong_count','truncated'][i]
            if name=='status':altered[4]=1
            if name=='wrong_address':altered[1]^=1
            if name=='wrong_count':altered[3]-=1
            bad=b'\xff'*(4 if name=='short_preamble' else preamble)+hart(altered)
            if name=='checksum':bad=bad[:-1]+bytes([bad[-1]^1])
            if name=='truncated':bad=bad[:-2]
            gap=rng.randrange(8,31)
            expected=bytes([0])+uid+bytes([22])
            out=[]
            if not i:out.append(dict(kind='published',tx=tx,rx=rx,gap=8,expect=expected))
            out.append(dict(kind=name,tx=tx,rx=bad,gap=gap,expect=bytes([[4,5,3,6,3,3,2][i],0,0,0,0])))
            out.append(dict(kind='recovery',tx=tx,rx=rx,gap=gap,expect=expected))
            yield addr,out


def symbols(role,data):
    for value in data:
        yield 0
        yield from [value>>i&1 for i in range(8)]
        yield int((value.bit_count()+(role==22))%2)
        yield 1

def wave(role,case):
    p=round(50000000/(38400 if role==17 else 1200))
    lead=case['gap']*p
    rows=['1']
    if lead:rows.append(f'{lead} 1')
    for i,x in enumerate(symbols(role,case['rx'])):
        if case['kind']=='bad_parity' and i==9:x^=1
        if case['kind']=='bad_stop' and i==10:x=0
        rows.append(f'{p} {x}')
    return '\n'.join(rows)+'\n'


def validate(role,case,path):
    edges=[tuple(map(int,r.split())) for r in path.read_text().splitlines()]
    active=False
    bursts=[]
    for n,raw in edges:
        on=bool(raw&256)
        if on and not active:bursts.append([])
        if on and (not active or bursts[-1][-1][1]!=(raw&1)):bursts[-1].append((n,raw&1))
        if not on and active:bursts[-1].append((n,-1))
        active=on
    assert len(bursts)==6,(len(bursts),edges[-12:])
    def at(rows,t):return next(v for n,v in reversed(rows) if n<=t)
    frame=bursts[0]
    assert frame[0][1]==1
    period=round(50000000/(38400 if role==17 else 1200))
    if role==17:
        assert [v for t,v in frame[:4]]==[1,0,1,0]
        assert frame[2][0]-frame[1][0]==4000
        assert frame[3][0]-frame[2][0]==25000+period*32
        frame=frame[3:]
    else:frame=frame[1:]
    start=frame[0][0]
    bits=list(symbols(role,case['tx']))
    assert frame[-1][0]-start==len(bits)*period
    assert all((t-start)%period==0 for t,_ in frame)
    assert [at(frame,start+period*j+period//2) for j in range(len(bits))]==bits
    diagnostic=[]
    for payload in bursts[1:]:
        edge=next(t for t,v in payload if not v)
        assert at(payload,edge+217)==0 and at(payload,edge+9*434+217)==1
        diagnostic.append(sum(at(payload,edge+(j+1)*434+217)<<j for j in range(8)))
    assert bytes(diagnostic)==case['expect'],(case,bytes(diagnostic).hex())
    assert edges[-1][1]>>16==(0xe0 if diagnostic[0] else 0xc1)
    return dict(clocks=edges[-1][0],tx=case['tx'].hex(),offered=case['rx'].hex(),
                result=bytes(diagnostic).hex(),gap_bits=case['gap'],period=period)
