"""A public TT pin peer. Expected corrections come from injected offsets."""
from generate import out,root,here,build
import binascii,ctypes,json,random,hashlib,subprocess as sp
seed=0x24d808
tick=ctypes.CDLL(str(out/'tdm8.so')).tick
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

def bits(values):
    return [int(v) for b in values for v in f'{b:08b}']

def packet(payload):
    # Independent polynomial long division. Firmware uses an 8-bit recurrence.
    word=(0xa7<<56)|(int.from_bytes(payload,'big')<<8)
    rem=word
    while rem>255:rem^=0x107<<(rem.bit_length()-9)
    return bits((word|rem).to_bytes(8,'big'))

def cases():
    rng=random.Random(seed)
    for tag,lag in [('limits',1),('isolated',12),('random',43),('cut',4),('reboot',31)]:
        tx=list(rng.randbytes(64));rx=list(rng.randbytes(64))
        if tag=='limits':
            tx=[0,255,128,127,1,254,85,170]*8;rx=tx[::-1]
        if tag=='isolated':
            tx=[1<<f if s==f else 0 for f in range(8) for s in range(8)]
            rx=[128>>f if s==7-f else 0 for f in range(8) for s in range(8)]
        yield tag,tx,bits(rx),lag,rx,[]
    # The first and final line frames are guards. A gap in one trial
    # allows a step change of phase without two overlapping sources.
    tx=list(rng.randbytes(48))
    for tag,shifts in [('clean',[0]*4),('crc',[0]*4),('sync',[0]*4),
            ('early_step',[0,None,-1,-1]),('late_step',[0,1,1,1]),
            ('beyond',[9,9,None,0])]+[(f'offset_{s:+d}',[s]*4) for s in range(-8,9) if s]:
        incoming=[0]*384
        report=[]
        for f,shift in enumerate(shifts,1):
            if shift is None:
                report.append(128)
                continue
            payload=rng.randbytes(6)
            framed=packet(payload)
            corrupt=f==2 and tag in ('crc','sync')
            if corrupt:framed[63 if tag=='crc' else 0]^=1
            start=64*f+shift
            incoming[start:start+64]=framed
            if corrupt or abs(shift)>8:report.append(128)
            else:report.extend([shift&255,*payload])
        yield tag,tx,incoming,rng.randint(1,42),report,shifts

def test(tag,tx,rx,lag,expected,shifts):
    d=build(tag,tx,bool(shifts))
    boot(d)
    meta=dict(case=tag,boot=sha(d/'boot.bin'),image=sha(d/'program.hpp'),
              firmware_bytes=(d/'fw.bin').stat().st_size,tx=bytes(tx).hex(),
              rx=''.join(map(str,rx)),lag=lag,offsets=shifts)
    prior=0;running=False;done=False;serial=[];start=None;report=[]
    edges=[];change=None;din=0;bitclocks=[];sync=[]
    for t in range(1,500001):
        if change and t==change[0]:din=change[1]
        raw=tick(1,0,(prior&64)|(din<<3))
        oe=(raw>>8)&255;val=raw&255
        assert not oe&~0xc7,(t,hex(raw))
        assert (oe&7) in (0,7)
        if oe&1:
            assert not done
            if not running:
                running=True;begin=t
                assert val&1
            elif t>begin:
                if (prior^val)&1:
                    if edges:assert t-edges[-1]==48,('phase',t,t-edges[-1],len(bitclocks))
                    edges.append(t)
                    if not val&1:
                        number=len(bitclocks)-1
                        change=(t+lag,rx[number] if number>=0 else 0)
                    else:
                        bitclocks.append(t)
                        sync.append((val>>1)&1)
                        serial.append((val>>2)&1)
                if (val^prior)&6:assert not val&1,('changed on high phase',t)
            if tag=='cut' and t-begin==10091:
                for _ in range(20):assert tick(0,0,0)==0
                return dict(**meta,clocks=t,reset=True,interrupted_after=10091)
        elif running:
            running=False;done=True
            meta['active_clocks']=t-begin
            meta['pins_done']=t
        if oe&128:
            assert done and oe==128
            if start is None:
                start=t;byte=0
                if not report:meta['first_report']=t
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
    else:raise AssertionError((tag,'deadline',len(bitclocks),hex(raw),report))
    assert serial==[0]+bits(tx),(len(serial),len(tx),report)
    assert sync==[int(j%64==0) for j in range(len(serial))]
    assert all(b-a==6144 for a,b in zip(bitclocks,bitclocks[64:]))
    assert report==expected,(tag,report,expected)
    return dict(**meta,clocks=t,uart=bytes(report).hex(),frames=len(tx)//8,
                frame_ticks=bitclocks[64]-bitclocks[0],half_bit_ticks=edges[1]-edges[0])

if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    sp.run(['sha256sum','-c',out/'rtl.sha256'],cwd=root,check=True)
    trials=[]
    for case in cases():
        trial=test(*case)
        print(trial['case'],trial['clocks'],trial.get('uart','cut'),flush=True)
        trials.append(trial)
    assert len({t['boot'] for t in trials if t['offsets']})==1
    files=[*here.glob('*.py'),here/'demo.cpp',here/'build.sh',here.parent/'pinbench/pins.hpp',
           root/'programs/uart_tx.ppe',root/'tools/assembler.py',
           *[root/'experiments/v8/sdk'/p for p in ['crt.S','rv.ld','ppe.hpp']],out/'tdm8.so']
    record=dict(seed=seed,clock_hz=49152000,deadline=500000,target='cross01',
                tools=[sp.check_output([c,'--version'],text=True).splitlines()[0] for c in ('verilator','riscv64-unknown-elf-g++','python3')],
                rtl={l.split()[1]:l.split()[0] for l in (out/'rtl.sha256').read_text().splitlines()},
                sources={str(p.relative_to(root)):sha(p) for p in sorted(files)},trials=trials)
    (out/'evidence.json').write_text(json.dumps(record,indent=2)+'\n')
