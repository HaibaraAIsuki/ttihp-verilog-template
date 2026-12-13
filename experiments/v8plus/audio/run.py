"""Check public pin periods, time slots and complete data. No internal reads."""
from generate import out,root,here,build
import binascii,ctypes,json,random,hashlib,sys,subprocess as sp
seed=0xa09d
tick=ctypes.CDLL(str(out/'audio.so')).tick
tick.argtypes=[ctypes.c_uint]*3
tick.restype=ctypes.c_uint
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def boot(d):
    blob=(d/'boot.bin').read_bytes()
    wire=b''.join(blob[i:i+4][::-1] for i in range(0,len(blob),4))
    crc=binascii.crc_hqx(wire,65535)
    for val in (0,0,1,1,1,1):assert not tick(val,0,0)&0xff00
    for k,v in enumerate(wire+crc.to_bytes(2,'big')):
        for nib in (v>>4,v&15):
            status=tick(1,(128 if k<4096 else 144)|nib,0)
            assert not status&0xff00
    assert status>>16==0x51 and tick(1,64,0)>>16==0xc0

def inspect_bmc(pin,samples,frames,corrupt):
    assert len(pin)==1536*frames,('duration',len(pin),1536*frames)
    half=pin[::12]
    assert all(pin[i]==half[i//12] for i in range(len(pin)))
    last=0;bad=[];status=[[],[]]
    for i in range(2*frames):
        part=half[i*64:i*64+64]
        align=''.join(str(b^last) for b in part[:8])
        want='11101000' if i==0 else '11100100' if i%2 else '11100010'
        assert align==want,(i,align,want)
        raw=[]
        for j in range(8,64,2):
            assert part[j]!=part[j-1],('BMC boundary',i,j)
            raw.append(int(part[j]!=part[j+1]))
        last=part[-1]
        if sum(raw)%2:bad.append(i)
        assert raw[:8]==[0]*8 and raw[24:26]==[0,0]
        v=int(''.join(map(str,raw[8:24][::-1])),2)
        assert v==samples[(i//2)%len(samples)][i%2]
        status[i%2].append(raw[26])
    assert bad==([2*frames-1] if corrupt else [])
    for ch in status:assert [i for i,v in enumerate(ch) if v]==[i for i in (24,25) if i<frames]
    return dict(frames=frames,subframes=frames*2,half_cells=len(half),parity_errors=bad,
                status_ones=[i for i,v in enumerate(status[0]) if v])

def test(kind,tag,tx,rx,frames,lag):
    opt=kind=='spdif';tdm=kind=='tdm'
    d=build(kind,tag,tx,frames)
    boot(d)
    meta=dict(case=tag,boot=sha(d/'boot.bin'),image=sha(d/'program.hpp'),
              firmware_bytes=(d/'fw.bin').stat().st_size,tx=tx,rx=rx,lag=lag)
    prior=0;running=False;done=False;serial=[];start=None;line=[];report=[]
    edges=[];change=None;din=0;marker=[];bitclocks=[];sync=[]
    half=24 if tdm else 48
    width=64 if tdm else 32
    rx_bits=[(v>>k)&1 for v in rx for k in reversed(range(16))]
    for t in range(1,400001):
        if change and t==change[0]:din=change[1]
        # UIO6 has a low external bias. A real pin readback carries the
        # terminal marker from PPE 1 to PPE 0. No external timing helper.
        raw=tick(1,0,(prior&64)|(din<<3))
        oe=(raw>>8)&255;val=raw&255
        assert not oe&~(0xc1 if opt else 0xc7),(t,hex(raw))
        if oe&64:marker.append(t)
        if oe&1:
            assert not done
            if not running:
                running=True;begin=t
                if not opt:assert val&1
            if opt:line.append(val&1)
            elif t>begin:
                if (prior^val)&1:
                    if edges:assert t-edges[-1]==half,('phase',t,t-edges[-1],len(bitclocks))
                    edges.append(t)
                    if not val&1:
                        number=len(bitclocks)-1
                        change=(t+lag,rx_bits[number] if number>=0 else 0)
                    else:
                        bitclocks.append(t)
                        sync.append((val>>1)&1)
                        serial.append((val>>2)&1)
                if (val^prior)&6:assert not val&1,('changed on high phase',t)
            if tag=='cut' and t-begin==1981:
                for _ in range(20):assert tick(0,0,0)==0
                return dict(**meta,clocks=t,reset=True,interrupted_after=1981)
        elif running:
            running=False;done=True
            meta['active_clocks']=t-begin
        if oe&128:
            assert done and oe==128
            if start is None:start=t;byte=0
            dt=t-start-2
            if dt>=0 and dt%128==64:
                k=dt//128
                if k==0:assert not val
                elif k<9:byte|=(val>>7)<<(k-1)
                else:assert val==128
        elif start is not None:
            assert t-start==1282
            report.append(byte);start=None
        if done and not oe and raw>>16==0xc1:break
        prior=val
    else:raise AssertionError((kind,tag,'deadline',len(line),len(bitclocks),hex(raw),report))
    meta.update(clocks=t,uart=report,marker_ticks=len(marker))
    if opt:
        assert report==[0],('tx failure',len(line),report)
        meta.update(inspect_bmc(line,tx,frames,tag=='parity'))
    else:
        wanted=[(w>>i)&1 for w in tx for i in reversed(range(16))]
        if tag=='empty':wanted=wanted[:-8]
        assert serial==[0]+wanted,(len(serial),len(wanted),report)
        phase=[int(j%width==0) if tdm else int((j%width)>=16) for j in range(len(serial))]
        assert sync==phase,(sync,phase)
        assert all(b-a==3072 for a,b in zip(bitclocks,bitclocks[width:]))
        packed=b''.join(v.to_bytes(2,'big') for v in rx)
        assert report==[224 if tag=='empty' else 0,*packed[:len(wanted)//8]],(report,packed)
        meta.update(bits_each_direction=len(wanted),clock_edges=len(edges),
                    frame_ticks=bitclocks[width]-bitclocks[0],half_bit_ticks=edges[1]-edges[0])
    return meta

def run(kind):
    rng=random.Random(seed+['i2s','tdm','spdif'].index(kind))
    trials=[]
    tags=['limits','random','isolated','cut','recovery','parity' if kind=='spdif' else 'empty','recovered']
    for i,tag in enumerate(tags):
        if kind=='spdif':
            tx=[(0,65535),(0x8000,0x7fff)] if not i else [(rng.randrange(65536),rng.randrange(65536)) for _ in range(4)]
            if tag=='isolated':tx=[(0x8000,0),(0,1)]
            n=192 if i<2 else 5
            rx=[]
        else:
            n=3
            slots=4 if kind=='tdm' else 2
            tx=[rng.randrange(65536) for _ in range(n*slots)]
            rx=[rng.randrange(65536) for _ in tx]
            if tag=='limits':
                tx=[0,65535,32767,32768,1,65534]*(slots//2);rx=tx[::-1]
            if tag=='isolated':
                tx=[0]*len(tx);rx=tx.copy()
                for j in range(n):
                    tx[j*slots+j%slots]=1<<j
                    rx[j*slots+(j+1)%slots]=0x8000>>j
        info=test(kind,tag,tx,rx,n,[1,17,5,4,10,8,16][i] if rx else 0)
        print(kind,tag,info.get('active_clocks'),info.get('clocks'),flush=True)
        trials.append(info)
    (out/(kind+'.json')).write_text(json.dumps(trials,indent=2)+'\n')

if __name__=='__main__':
    sp.run(['sha256sum','-c',out/'rtl.sha256'],cwd=root,check=True)
    for kind in sys.argv[1:] or ['i2s','tdm','spdif']:run(kind)
