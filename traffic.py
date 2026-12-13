"""Sustained independent maximum-size frame traffic at both C+ RMII speeds."""
from pathlib import Path
from collections import Counter
import hashlib,json,random,subprocess as sp,zlib
here=Path(__file__).resolve().parent
out=here/'runs/bulk'
boots=here/'sdk/build'
reference={'checks':json.loads((here/'test/fixtures.json').read_text())}
MAXIMUM=128
SEED=0x15a08
PRE=b'\x55'*7+b'\xd5'
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def body(src,n):
    return bytes.fromhex('0200000000')+bytes([src^3])+bytes.fromhex('0200000000')+bytes([src])+bytes.fromhex('88b5')+src_rng[src].randbytes(n)
def ether(b):return PRE+b+zlib.crc32(b).to_bytes(4,'little')
def nibbles(b):return bytes(v for x in b for v in (x&15,x>>4))
def symbols(b,rep,base,shift,tail=False):
    lookup=[bytes([base|(((v>>i)&3)<<shift)])*rep for v in range(256) for i in (0,2,4,6)]
    y=bytearray().join(lookup[4*x+j] for x in b for j in range(4))
    if tail:
        for i in range(8,0,-2):
            for k in range(rep):y[-i*rep+k]&=~0x40
    return y
def expected_good(b):
    crc=0xffffffff
    for x in b[8:]:
        crc^=x
        for _ in range(8):crc=(crc>>1)^(0xedb88320 if crc&1 else 0)
    return crc==0xdebb20e3

def run(speed):
    global src_rng
    src_rng={i:random.Random(SEED+i) for i in (1,2)}
    stall_rng=random.Random(SEED+3)
    rep=100//speed
    ui=bytearray();pads=bytearray();wire=bytearray()
    tokens=[];accepted=0;txactive=0;count=Counter()
    td,rd=hashlib.sha256(),hashlib.sha256()
    def alloc(end):
        if len(ui)<end:
            inc=end-len(ui)
            ui.extend(b'\x60'*inc);pads.extend(bytes(inc));wire.extend(bytes(inc))
    def send(at,b,early=False,starve=False):
        nonlocal accepted,txactive
        frame=PRE+b if starve else ether(b.ljust(60,b'\0'))
        raw=symbols(frame,rep,4,0)
        end=at+len(raw);alloc(end+48*rep)
        wire[at:end]=raw;txactive+=len(raw)
        host=nibbles(b)
        accepted+=len(host)
        for j,n in enumerate(host):
            t=at-1+(32*rep+j*2*rep if j else -4*rep if early else 0)
            assert not (ui[t]&16)
            ui[t]=0x70|n|((not starve and j==len(host)-1)<<7)
        return end
    def receive(at,b,kind,idx):
        pkt=ether(b)
        if kind=='fcs':pkt=pkt[:-1]+bytes([pkt[-1]^128])
        if kind=='sfd':pkt=pkt[:7]+b'\x55'+pkt[8:]
        if kind=='body_bit':pkt=pkt[:34]+bytes([pkt[34]^4])+pkt[35:]
        if kind=='preamble':pkt=pkt[:3]+b'\x54'+pkt[4:]
        assert expected_good(pkt)==(kind not in ('fcs','body_bit'))
        raw=symbols(pkt,rep,64,4,idx%2==0)
        if kind=='rx_er':raw[69*rep+rep-1]|=128
        end=at+len(raw);alloc(end+48*rep)
        pads[at-2*rep:at]=b'\x40'*(2*rep);pads[at:end]=raw
        data=nibbles(pkt)
        code={'fcs':4,'body_bit':4,'sfd':8,'preamble':8,'runt':8,'giant':8,'rx_er':1,'overflow':2}.get(kind,0)
        if kind=='overflow':
            for t in range(at,end+3*rep):ui[t]&=~32
            data=data[:3]
        elif kind=='max':
            # Pause a few clocks at a seeded phase, without exhausting the
            # three data slots. The peer never stops presenting RMII data.
            pause=at+stall_rng.randint(20,5900)*rep
            for t in range(pause,pause+3*rep):ui[t]&=~32
        tokens.append((kind,data,code))
        count[kind]+=1
        return end

    at=8*rep;origin=at
    for j in range(MAXIMUM):
        left=body(1,1500);right=body(2,1500)
        assert left[14:]!=right[14:]
        td.update(left[14:]);rd.update(right[14:])
        end=send(at,left,j!=0)
        # Independent PHY starts 13 dibits later than TX. This also tests
        # service while the two directions sit at different nibble phases.
        assert receive(at+13*rep,right,'max',j)==end+13*rep
        at=end+48*rep
    burst_ticks=at-origin
    assert burst_ticks==MAXIMUM*6152*rep
    at+=32*rep
    extra=[('runt',45),('min',46),('min_plus',47),('max_minus',1499),('giant',1501),
           ('fcs',1500),('body_bit',1500),('preamble',1500),('sfd',1500),('rx_er',1500),
           ('overflow',1500),('clean_after_drop',1500)]
    for j,(kind,size) in enumerate(extra):
        end=send(at,body(1,min(size,1500)))
        other=receive(at,body(2,size),kind,j)
        at=max(end,other)+48*rep
    stop=send(at,b'\x81',starve=True)
    ui[stop+3*rep]=0xff
    accepted+=1
    # The final recovery is short to fit the unchanged firmware's timeout.
    at=stop+48*rep
    end=send(at,body(1,46),early=True)
    assert receive(at,body(2,46),'clean_after_starve',1)==end
    n=end+4*rep
    trace=bytearray(3*n)
    trace[::3]=ui[:n];trace[1::3]=pads[:n];trace[2::3]=wire[:n]
    path=out/f'{speed}.stimuli';path.write_bytes(trace)
    boot=boots/f'{speed}.hex';rx=out/f'{speed}.rx'
    assert sha(boot)==reference['checks'][str(speed)]['boot']
    cmd=[out/'driver',boot,path,rx,str(speed)]
    result=sp.run(cmd,text=True,capture_output=True)
    (out/f'{speed}.log').write_text(result.stdout+result.stderr)
    if result.returncode:raise AssertionError(result.stderr)
    info=json.loads(result.stdout)
    assert info['host_tx_nibbles']==accepted and info['tx_enabled_clocks']==txactive and info['mac_clocks']==n
    host=rx.read_bytes()
    assert len(host)==info['host_rx_items']
    position=0;verdicts=Counter()
    for i,(kind,expected,code) in enumerate(tokens):
        got=host[position:position+len(expected)]
        assert got==expected,(speed,i,kind,position)
        position+=len(expected)
        assert host[position]==16+code,(speed,i,kind,host[position],code)
        verdicts[code]+=1;position+=1
    assert position==len(host)
    assert verdicts=={0:MAXIMUM+5,1:1,2:1,4:2,8:4}
    info.update(boot_sha256=sha(boot),stimuli_sha256=sha(path),received_sha256=sha(rx),
            tx_payload_digest=td.hexdigest(),rx_payload_digest=rd.hexdigest(),
            sustained_frames_each_direction=MAXIMUM,bytes_per_payload=1500,each_direction_bytes=MAXIMUM*1500,
            sustained_ticks_with_gap=burst_ticks,seconds_with_gap=burst_ticks/50e6,
            payload_mbps_each_direction=MAXIMUM*1500*8*50/burst_ticks,
            phase_offset_ticks=13*rep,minimum_gap_ticks=48*rep,
            injected_rx_cases=dict(count),observed_rx_terminal_codes=dict(verdicts),
            expected_overflow_drops=1,tx_truncations=1,tx_recovery=1,rx_recovery=2,
            lost_valid_frames=0,unexpected_rejections=0,unexpected_starvation=0,silent_mismatches=0)
    print(speed,info,flush=True)
    return info
