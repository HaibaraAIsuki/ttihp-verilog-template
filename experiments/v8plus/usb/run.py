"""Independent LS symbol source, CRC long division, and public pin trace checker."""
from generate import out,root,here,build
import binascii,ctypes,json,random,hashlib,sys,subprocess as sp
seed=0x1eaf
rng=random.Random(seed)
tick=ctypes.CDLL(str(out/'usb.so')).tick
tick.argtypes=[ctypes.c_uint]*3
tick.restype=ctypes.c_uint
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def boot(d):
    blob=(d/'boot.bin').read_bytes()
    wire=b''.join(blob[i:i+4][::-1] for i in range(0,len(blob),4))
    crc=binascii.crc_hqx(wire,65535)
    for val in (0,0,1,1,1,1):assert not tick(val,0,2)&0xff00
    for k,v in enumerate(wire+crc.to_bytes(2,'big')):
        for nib in (v>>4,v&15):
            status=tick(1,(128 if k<4096 else 144)|nib,2)
            assert not status&0xff00
    assert status>>16==0x51 and tick(1,64,2)>>16==0xc0

def crc(value,n,width,poly):
    mask=(1<<width)-1
    stream=int(f'{value:0{n}b}'[::-1],2) if n else 0
    remainder=(stream<<width)^(mask<<n)
    for i in range(n-1,-1,-1):
        if remainder&(1<<(i+width)):remainder^=poly<<i
    return int(f'{mask^remainder:0{width}b}'[::-1],2)
def token(pid=0x69,addr=5,ep=1):
    value=addr|(ep<<7)
    return bytes([pid])+(value|(crc(value,11,5,0x25)<<11)).to_bytes(2,'little')
def data(pid,payload):
    value=int.from_bytes(payload,'little')
    return bytes([pid])+payload+crc(value,len(payload)*8,16,0x18005).to_bytes(2,'little')
def encode(packet,fault):
    levels=[];ones=0;level=2;stuff=0
    for byte in b'\x80'+packet:
        for i in range(8):
            if (byte>>i)&1:ones+=1
            else:level^=3;ones=0
            levels.append(level)
            if ones==6:
                stuff+=1;ones=0
                if fault!='stuff':
                    level^=3;levels.append(level)
    if fault=='stuff':assert stuff>0
    if fault=='sync':levels[3]^=3
    if fault=='se1':levels[10]=3
    if fault=='short':levels.pop()
    levels+=([0,2,2] if fault=='short_eop' else [0,0,0] if fault=='long_eop' else [0,0,2])
    return levels,stuff

def nak_decode(samples):
    assert len(samples)==19*32
    symbols=samples[::32]
    assert all(v==symbols[i//32] for i,v in enumerate(samples))
    assert symbols[-3:]==[0,0,2]
    raw=[]
    last=2
    for v in symbols[:-3]:
        assert v in (1,2)
        raw.append(int(last==v))
        last=v
    assert raw[:8]==[0]*7+[1]
    assert sum(b<<i for i,b in enumerate(raw[8:]))==0x5a

def trial(d,packet,case='normal',code=0,delay=8,ppm=0):
    reply=d.name=='nak'
    boot(d)
    levels,stuff=encode(packet,case)
    edges=[round(i*32*(1+ppm/1e6)) for i in range(len(levels)+1)]
    waveform=[v for i,v in enumerate(levels) for _ in range(edges[i+1]-edges[i])]
    begin=None;tx=[];report=[];mark=None;turn=None
    rec=dict(packet=packet.hex(),case=case,stuffed=stuff,launch=delay,ppm=ppm)
    for t in range(1,90001):
        dt=t-begin if begin is not None else -1
        active=0<=dt<len(waveform) and case!='timeout'
        level=waveform[dt] if active else 2
        if case=='cut' and dt==360:
            for _ in range(12):assert tick(0,0,2)==0
            return dict(**rec,reset=True,clocks=t)
        raw=tick(1,0,level)
        oe=(raw>>8)&255;v=raw&255
        assert oe in (0,4,7,128),(t,hex(raw))
        if oe&4 and begin is None:begin=t+delay
        if oe&3:
            assert not active and reply and code==0
            if not tx:turn=dt-edges[-2]
            tx.append(v&3)
        if oe&128:
            if mark is None:mark=t;byte=0
            delta=t-mark-2
            if delta>=0 and delta%128==64:
                k=delta//128
                if k==0:assert v==0
                elif k<9:byte|=(v>>7)<<(k-1)
                else:assert v==128
        elif mark is not None:
            assert t-mark==1282
            report.append(byte);mark=None
        if report and raw>>16==0xc1:break
    else:raise AssertionError(('timeout',packet,case,hex(raw),report))
    expected=[code] if code or reply else [0,*packet]
    assert report==expected,(d.name,packet,case,report,expected,stuff)
    if reply and not code:
        assert 64<=turn<=240,turn
        nak_decode(tx)
    else:assert not tx
    return dict(**rec,uart=report,clocks=t,turn_from_j=turn,tx_ticks=len(tx))

def run(reply):
    d=build(reply)
    cases=[]
    def add(*args,**kw):
        result=trial(d,*args,**kw)
        print(d.name,result,flush=True)
        cases.append(result)
    assert token()==bytes.fromhex('698560')
    assert data(0xc3,b'123456789')[-2:]==bytes.fromhex('c8b4')
    if not reply:
        for p in (b'\xd2',b'\x5a',b'\x1e',token(),token(0xe1,127,15),token(0x2d,0,0),
                  data(0xc3,b''),data(0x4b,b'\xff'*8),data(0xc3,bytes(8))):add(p)
        for i in range(14):
            payload=rng.randbytes(rng.randrange(9))
            add(data([0xc3,0x4b][i%2],payload),'random',delay=rng.randint(3,160),ppm=rng.choice([-1500,0,1500]))
        corrupt=data(0xc3,b'\xff'*8)
        faults=[(b'\xd3','pid',226),(token()[:-1]+b'\x61','crc5',227),
                (corrupt[:-1]+bytes([corrupt[-1]^2]),'crc16',227),(corrupt,'stuff',225),
                (data(0xc3,b'123456789'),'oversize',228),(b'\xd2','short',228)]
    else:
        for i in range(6):add(token(),'addressed',delay=rng.randint(3,140),ppm=rng.choice([-1500,0,1500]))
        faults=[(token(addr=6),'other_address',224),(token(ep=2),'other_ep',224),
                (token(0xe1),'out',224),(token()[:-1]+b'\x61','crc5',224)]
    faults+=[(token(),f,224) for f in ('sync','se1','short_eop','long_eop','timeout','cut')]
    for packet,fault,code in faults:
        add(packet,fault,code)
        add(token(),'recovery')
    return dict(trials=cases,boot=sha(d/'boot.bin'),program=sha(d/'receiver.ppe'),
                firmware_bytes=(d/'fw.bin').stat().st_size,deadline_expired=0,lost=0,unexpected_mismatch=0)

if __name__=='__main__':
    sp.run(['sha256sum','-c',out/'rtl.sha256'],cwd=root,check=True)
    result=dict(variant='cross01',clock_hz=48000000,seed=seed,deadline=90000,
                rx=run(False),nak=run(True),
                tools=[sp.check_output([c,'--version'],text=True).splitlines()[0] for c in ('verilator','riscv64-unknown-elf-g++','python3')],
                rtl={l.split()[1]:l.split()[0] for l in (out/'rtl.sha256').read_text().splitlines()},
                sources={p.name:sha(p) for p in sorted(here.iterdir()) if p.suffix in ('.cpp','.py','.sh')})
    (out/'evidence.json').write_text(json.dumps(result,indent=2)+'\n')
