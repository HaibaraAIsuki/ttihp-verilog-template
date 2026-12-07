"""Wire-oriented oracle. No assembler or target support code is imported."""
def reverse(v,n):
    return int(f'{v:0{n}b}'[::-1],2)


def rtu(data):
    r=65535
    for b in data:
        r^=reverse(b,8)<<8
        for _ in range(8):r=((r<<1)^(0x8005 if r&0x8000 else 0))&65535
    return data+reverse(r,16).to_bytes(2,'little')


def ascii_frame(data):
    return b':'+(data+bytes([-sum(data)%256])).hex().upper().encode()+b'\r\n'


def protect(v):
    return v|(((v&0x17).bit_count()&1)<<6)|(((v&0x3a).bit_count()%2==0)<<7)


def lin_check(pid,payload):
    return 255-((pid+sum(payload)-1)%255+1)


def plan(role,rng):
    assert rtu(b'123456789')[-2:]==b'\x37\x4b'
    assert protect(0x12)==0x92 and protect(0x3d)==0x7d
    for i in range(8):
        addr=[0,65535]+[rng.randrange(65536) for _ in range(6)]
        addr=addr[i]
        val=([0,65535]+[rng.randrange(65536) for _ in range(6)])[i].to_bytes(2,'big')
        cases=[]
        gap=103000 if role==11 else 20000 if role==12 else 3200
        def add(kind,rx,code=0,value=b'',delay=gap):
            cases.append(dict(kind=kind,tx=tx,rx=rx,expect=bytes([code])+value.ljust(4,b'\0'),gap=delay))
        if role in (11,12):
            ident=(1,247,17,67,143,3,21,50)[i]
            encode=rtu if role==11 else ascii_frame
            tx=encode(bytes([ident,3])+addr.to_bytes(2,'big')+b'\x00\x01')
            payload=bytes([ident,3,2])+val
            rx=encode(payload)
            if i==0:
                add('normal',rx,0,val)
                add('exception',encode(bytes([ident,0x83,2])),128,b'\x02')
                add('wrong_unit',encode(bytes([ident+1])+payload[1:]),3)
            if i==1:
                bad=bytearray(rx)
                if role==11:bad[-1]^=1
                else:bad[-3]=ord('0') if bad[-3]!=ord('0') else ord('1')
                add('bad_checksum',bytes(bad),4)
            if role==11:
                if i==2:add('short_gap',rx,1,delay=90000)
                if i==3:add('split_frame',rx,1)
                if i==4:add('bad_stop',rx,1)
            else:
                if i==2:add('bad_colon',b';'+rx[1:],3)
                if i==3:add('bad_hex',rx[:5]+b'G'+rx[6:],3)
                if i==4:add('bad_crlf',rx[:-2]+b'!\n',3)
            if i==5:add('wrong_shape',encode(bytes([ident,3,1])+val),3)
            if i==6:add('exception',encode(bytes([ident,0x83,3])),128,b'\x03')
            add('recovery' if i<6 else 'random',rx,0,val,delay=gap if i<6 else
                (rng.randrange(100700,140000) if role==11 else rng.randrange(15000,50000)))
        elif role==15:
            ident=([0,59,18]+[rng.randrange(60) for _ in range(5)])[i]
            tx=bytes([0x55,protect(ident)])
            rx=val+bytes([lin_check(tx[1],val)])
            if i==0:add('normal',rx,0,val)
            if i==1:add('checksum',rx[:2]+bytes([rx[-1]^1]),4)
            if i==2:add('missing',b'',2)
            if i==3:add('truncated',rx[:2],2)
            if i==4:add('bad_stop',rx,1)
            add(('recovery' if i else 'limit') if i<=4 else 'random',rx,0,val,
                delay=(5300 if i else 1) if i<=4 else rng.randrange(1,6500))
        else:
            ident=[0,15,3,9,12,2,14,5][i]
            addr&=0x7f7f
            tx=bytes([0x90+ident,addr>>8,0x60,addr&127,0xf8,0])
            key,velocity=[v&127 for v in val]
            status=0x90+ident
            prefix=bytes([status,0x40,0x56])
            rx=bytearray(prefix+bytes([key,velocity]))
            rx.insert(i%5,0xf8)
            if i==0:add('normal',prefix+bytes([0x42,0x5a]),0,bytes([0x42,0x5a,0,status]))
            if i==1:add('truncated',prefix+b'\x22',2)
            if i==2:add('no_status',b'\x23\x40',3)
            if i==3:add('partial_status',prefix+bytes([42,status]),3)
            if i==4:add('bad_stop',bytes(rx),1)
            if i>4:rx.insert(4,0xf8)
            add(('recovery' if i else 'limit') if i<=4 else 'random',bytes(rx),0,
                bytes([key,velocity,1+int(i>4),status]))
        yield ident,addr,cases


def width(role):
    baud={11:19200,12:9600,15:19200,26:31250}[role]
    return round(50000000/baud), 7 if role==12 else 8, 2 if role in (11,12) else 1


def check_tx(role,levels,case):
    period,bits,stops=width(role)
    start=levels.index(0)
    if role==15:
        stop=levels.index(1,start)
        assert stop-start==13*period,(start,stop)
        start=levels.index(0,stop)
        assert start-stop==2*period,(start,stop)
    if role==11:assert start*2>=77*period
    stride=period*(bits+1+stops)
    decoded=[]
    assert len(levels)-start==stride*len(case['tx']),(len(levels),start,stride,len(case['tx']))
    for pos in range(start,len(levels),stride):
        word=levels[pos:pos+stride]
        assert word[:period]==bytes(period) and word[-period*stops:]==b'\x01'*(period*stops)
        cells=[word[j*period:(j+1)*period] for j in range(1,bits+1)]
        assert all(c==c[:1]*period for c in cells)
        decoded.append(sum(c[0]<<j for j,c in enumerate(cells)))
    assert bytes(decoded)==case['tx'],(bytes(decoded),case['tx'])


def response_wave(role,case):
    period,bits,stops=width(role)
    wave=bytearray(b'\xff'*case['gap'])
    for i,b in enumerate(case['rx']):
        if i==2 and case['kind']=='split_frame':wave.extend(b'\xff'*(20*period))
        cells=[0]+[b>>j&1 for j in range(bits)]+[1]*stops
        if case['kind']=='bad_stop' and i==0:cells[bits+1]=0
        for bit in cells:wave.extend(bytes([255 if bit else 251])*period)
    return wave


def report_bytes(runs):
    assert len(runs)==5,len(runs)
    decoded=[]
    for levels in runs:
        start=levels.index(0)
        assert levels[start:start+434]==bytes(434)
        assert levels[start+9*434:start+10*434]==b'\x01'*434
        decoded.append(sum(levels[start+434*(j+1)+217]<<j for j in range(8)))
    return bytes(decoded)
