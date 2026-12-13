"""Independent normalized peer and passive decoders. Times in 50 MHz clocks."""
def pairs(value,width):
    return [v for bit in f'{value:0{width}b}' for v in (int(bit=='0'),int(bit=='1'))]


def cases(role,rng):
    for i in range(5):
        group=[]
        def add(name,wave,rc=0,data=b''):
            group.append((name,wave,bytes([rc])+data.ljust(4,b'\0')))
        flip=i%2
        if role==20:
            addr=[0,63]+[rng.randrange(64) for _ in range(3)]
            addr=addr[i]
            value=0x90
            reply=[0,255]+[rng.randrange(256) for _ in range(3)]
            reply=reply[i]
            period=20833
            def dali(delay,corrupt=None):
                cells=pairs(256+reply,9)+[1]*4
                if corrupt is not None:cells[corrupt]^=1
                return [(delay*period,1)]+[(period,bit) for bit in cells]
            if i==0:add('silent',[],2)
            if i==1:add('early',dali(6),1)
            if i==2:add('late',dali(23),2)
            if i==3:add('bad_pair',dali(11,5),3)
            if i==4:add('bad_stop',dali(12,20),1)
            add('recovery',dali([7,22,8,17,15][i]),0,bytes([reply]))
        elif role==27:
            addr,value=([(0,0),(255,255)]+[(rng.randrange(256),rng.randrange(256)) for _ in range(3)])[i]
            a,b=[rng.randrange(256) for _ in range(2)]
            def nec(scale=1,error=None):
                octets=[a,a^255,b,b^255]
                if error=='bad_address':octets[1]^=1
                if error=='bad_command':octets[3]^=128
                unit=round(28125*scale)
                seq=[(16 if error!='short_leader' else 12,1),(8,0)]
                for octet in octets:
                    for j in range(8):seq += [(1,1),(3 if octet>>j&1 else 1,0)]
                seq += [(1,1),(75,0),(16,1),(8 if error=='bad_repeat' else 4,0),(1,1),(4,0)]
                return [(10000,0)]+[(n*unit,v) for n,v in seq]
            if i<4:
                error=['bad_address','bad_command','short_leader','bad_repeat'][i]
                add(error,nec(error=error),4 if i<2 else 1)
            add('recovery' if i<4 else 'random',nec([1,0.98,1.02,1.01,0.99][i]),0,bytes([a,b,1]))
        else:
            addr,value=([(0,0),(31,63)]+[(rng.randrange(32),rng.randrange(64)) for _ in range(3)])[i]
            a,b,t=[rng.randrange(n) for n in (32,64,2)]
            def rc5(error=None):
                stim=[]
                for j in range(2):
                    toggle=t^(flip&j)
                    frame=(3<<12)|(toggle<<11)|(a<<6)|b
                    if j and error=='changed':frame^=1
                    if j and error=='start':frame^=1<<12
                    halves=pairs(frame,14)
                    if j and error=='bad_pair':halves[10]^=1
                    duration=[44450,44450,44450,44100,44800][i]
                    stim += [(duration,l) for l in halves]+[(5700000-28*duration,0)]
                return stim
            if i<3:
                error=['changed','bad_pair','start'][i]
                add(error,rc5(error),5 if i==0 else 3)
            add('recovery' if i<3 else 'random',rc5(),0,bytes([a,b,flip,t^flip]))
        yield addr,value,flip,group


def validate(role,edges,addr,value,flip):
    # Split the role and the later five UART status bursts by output enable.
    bursts=[]
    active=False
    for n,raw in edges:
        on=bool(raw&256)
        if on and not active:bursts.append([])
        if on and (not active or bursts[-1][-1][1]!=(raw&1)):bursts[-1].append((n,raw&1))
        if not on and active:bursts[-1].append((n,-1))
        active=on
    assert len(bursts)==6,(len(bursts),edges[-10:])
    def at(rows,t):
        return next(v for n,v in reversed(rows) if n<=t)
    result=[]
    for part in bursts[1:]:
        start=next(n for n,v in part if v==0)
        assert at(part,start+217)==0 and at(part,start+434*9+217)==1
        result.append(sum(at(part,start+434*(j+1)+217)<<j for j in range(8)))
    part=bursts[0]
    if role==20:
        h=20833
        start=part[1][0]
        assert part[0][1]==1 and part[1][1]==0
        cells=pairs((1<<16)|((2*addr+1)<<8)|value,17)+[1]*4
        assert part[-1][0]-start==38*h,(part[-1][0]-start,38*h)
        assert all(at(part,start+j*h+h//2)==bit for j,bit in enumerate(cells))
        assert all((n-start)%h==0 for n,_ in part[1:])
        detail=dict(halves=38,half_ticks=h)
    else:
        rise=[n for n,v in part if v==1]
        fall=[n for n,v in part[1:] if v==0]
        expected=1316 if role==27 else 1389
        assert len(rise)==len(fall)
        assert all(b-a==expected//3 for a,b in zip(rise,fall))
        gaps=[b-a for a,b in zip(rise,rise[1:])]
        if role==27:
            split=[0]+[i+1 for i,t in enumerate(gaps) if t>2000]+[len(rise)]
            count=[b-a for a,b in zip(split,split[1:])]
            assert count==[342]+[21]*33+[342,21],count
            assert all(p in (1316,1317) for p in gaps if p<2000)
            first=[rise[k] for k in split[:-1]]
            assert abs(first[1]-first[0]-675000)<200
            assert abs(first[-1]-first[-2]-562500)<200
            assert abs(first[-2]-first[0]-5500000)<10
            durations=[b-a for a,b in zip(first[1:33],first[2:34])]
            assert all(t in (56250,112500) for t in durations),durations
            decoded=bytes(sum((t>84000)<<j for j,t in enumerate(durations[i:i+8])) for i in range(0,32,8))
            assert decoded==bytes([addr,255-addr,value,255-value])
            detail=dict(carrier=expected,pulses=len(rise),repeat_ticks=first[-2]-first[0],tx=decoded.hex())
        else:
            assert len(rise)==28*32,len(rise)
            first=rise[0]
            for i in range(2):
                payload=0x3000|((flip&i)<<11)|(addr<<6)|value
                cells=pairs(payload,14)
                counts=[0]*28
                for n in rise[i*448:(i+1)*448]:
                    k=1+(n-first-5700000*i+100)//44451
                    assert 0<=k<28
                    counts[k]+=1
                assert counts==[32*v for v in cells],counts
            assert all(t in (1389,1392) or t>44000 for t in gaps),sorted(set(gaps))
            assert rise[448]-rise[0]==5700000
            detail=dict(carrier=expected,pulses=len(rise),repeat_ticks=rise[448]-rise[0],toggle_change=flip)
    return bytes(result),detail
