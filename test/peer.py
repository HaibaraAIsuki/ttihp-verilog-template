from pathlib import Path
import random,zlib
seed=72313
preamble=b'\x55'*7+b'\xd5'

def fcs(body):
    # Reflected Ethernet polynomial, independent of the host zlib generator.
    crc=0xffffffff
    for v in body:
        crc^=v
        for _ in range(8):
            crc=(crc>>1)^(0xedb88320 if crc&1 else 0)
    return (crc^0xffffffff).to_bytes(4,'little')

def valid(frame):
    return frame.startswith(preamble) and len(frame)>=72 and fcs(frame[8:-4])==frame[-4:]

def frame(rng,size):
    body=bytes.fromhex('02000000001102000000002288b5')+rng.randbytes(size)
    return preamble+body+zlib.crc32(body).to_bytes(4,'little')

def symbols(payload,width):
    return [(v>>k)&((1<<width)-1) for v in payload for k in range(0,8,width)]

def make(speed,small,raw=False):
    r=random.Random(seed)
    rep=100//speed
    ui={}; pads={}; wire={}; rx=[]; starts=[]; tx=[];gaps=[]
    start=8*rep
    def send(at,body,early=0,last=True):
        # The first body nibble triggers PRE. All other input traffic is
        # offered during the body, one reference edge before it is needed.
        if raw:
            host=body if not last else preamble+body+zlib.crc32(body).to_bytes(4,'little')
            packet=host
        else:
            host=body
            padded=body.ljust(60,b'\0')
            packet=preamble+(padded+zlib.crc32(padded).to_bytes(4,'little') if last else body)
        n=symbols(host,4)
        for i,v in enumerate(n):
            t=at-1+2*rep*i+((32*rep if not raw else 0) if i else -early)
            assert t not in ui
            ui[t]=0x70|v|((last and i==len(n)-1)<<7)
        for i,v in enumerate(symbols(packet,2)):
            for k in range(rep):wire[at+rep*i+k]=4|v
        tx.append(packet)
        return at+4*rep*len(packet)
    def receive(at,data,tail=False,err=False):
        for t in range(at-3*rep,at):pads[t]=64
        dibits=symbols(data,2)
        for i,v in enumerate(dibits):
            carrier=not(tail and i>=len(dibits)-8 and i%2==0)
            for k in range(rep):pads[at+rep*i+k]=(carrier<<6)|(v<<4)
        if err:pads[at+70*rep+rep-1]|=128
        return at+len(dibits)*rep

    sizes=([1,47] if small else [0,1,45,46,47,256,1500])
    if raw:sizes=[46,47]
    # Include frame lengths below the 46-byte payload minimum. Hardware
    # extends them with zeros, and the independent peer checks the FCS.
    for i,size in enumerate(sizes+[46]*6):
        kind=i-len(sizes)
        body=frame(r,size)[8:-4]
        b=frame(r,max(46,size))
        err=kind==0
        corrupt=kind==1
        overflow=kind==2
        if corrupt:b=b[:-1]+bytes([b[-1]^1])
        if kind==3:b=b[:7]+b'\x55'+b[8:]
        if kind==4:b=frame(r,45)
        starts.append(start)
        end=send(start,body,early=0 if i in (0,1) else 4*rep)
        assert receive(start,b,tail=i%2==0,err=err)<=end
        if overflow:
            for t in range(start,end+3*rep):ui[t]=ui.get(t,0x60)&~32
            rx.append((symbols(b,4)[:3],2,False))
        else:
            code=int(err) | (0 if raw else (4 if corrupt else 8 if kind in (3,4) else 0))
            rx.append((symbols(b,4),code,not corrupt and kind not in (3,4)))
        gaps.append((64 if i==0 else 48)*rep)
        start=end+gaps[-1]
    bad_end=send(start,b'\x55',last=False)
    ui[bad_end+3*rep]=0xff
    gaps.append(48*rep)
    end=send(bad_end+48*rep,frame(r,46)[8:-4],early=3*rep)
    n=end+3*rep
    stimuli=[(ui.get(t,0x60),pads.get(t,0)) for t in range(n)]
    Path(f'{speed}.txt').write_text(''.join(f'{u:02x} {p:02x}\n' for u,p in stimuli))
    return stimuli,wire,rx,tx,starts,rep,bad_end,gaps

def decode(bits):
    assert len(bits)%4==0
    return bytes(sum(bits[i+j]<<(2*j) for j in range(4)) for i in range(0,len(bits),4))

def inspect(speed,info,combined,raw_mode=False):
    stimuli,wire,rx,tx,starts,rep,bad_end,expected_gaps=info
    trace=[tuple(int(v,16) for v in s.split()) for s in Path(f'{speed}.trace').read_text().splitlines()]
    assert len(trace)==len(stimuli)
    received=[]; content=[]; captures=[]; chunk=[]; gaps=[]; last=None; held=None
    for t,((u,p),(status,drive)) in enumerate(zip(stimuli,trace)):
        assert (drive&7)==wire.get(t,0),(speed,t,drive,wire.get(t,0))
        if combined:assert status>>6==2
        else:
            assert bool(status&128)==(t>=bad_end)
            assert bool(status&64)==(t>starts[-6]+71*rep-1)
        if u&16:assert status&16,('backpressure on scheduled nibble',t)
        if drive&4:
            if not chunk and last is not None:gaps.append(t-last-1)
            chunk.append(drive&3);last=t
        elif chunk:
            assert len(chunk)%(4*rep)==0
            captures.append(decode(chunk[::rep]));chunk=[]
        beat=(status&15,drive&8)
        if held is not None:assert status&32 and held==beat
        held=beat if status&32 and not u&32 else None
        if status&32 and u&32:
            if drive&8:received.append((content,status&15));content=[]
            else:content.append(status&15)
    assert not chunk and captures==tx
    assert all(valid(c) for c in captures if len(c)>=72) and not valid(captures[-2])
    assert gaps==expected_gaps,gaps
    assert not content and len(received)==len(rx),(len(received),len(rx))
    for j,((actual,token),(expected,code,good_crc)) in enumerate(zip(received,rx)):
        assert actual==expected and token==code,(j,len(actual),len(expected),token,code)
        if code!=2:
            raw=bytes(a+16*b for a,b in zip(actual[::2],actual[1::2]))
            assert valid(raw)==good_crc
    return dict(edges=len(trace),good_tx=len(tx)-1,rx_clean=len(rx)-5,rx_fcs_injected=1,hardware_fcs_rejection=int(not raw_mode),hardware_format_rejections=0 if raw_mode else 2,tx_padded=0 if raw_mode else 1 if combined else 3,rx_er=1,
                rx_dropped=1,tx_truncated=1,exact_gap_edges=48*rep,observed_gaps=sorted(set(gaps)),concurrent_frames=len(rx),
                longest_complete_frame_with_preamble=max(map(len,tx)))

