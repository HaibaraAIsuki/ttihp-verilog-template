# SPDX-License-Identifier: Apache-2.0
"""Generate a public-pin-only ACZ702 checker, including directed and fault cases."""
from pathlib import Path
import sys,hashlib,subprocess as sp,re,itertools,binascii,json

if not __debug__:
    raise SystemExit("Assertions required")
root=Path(__file__).resolve().parents[3]
suite=Path(sys.argv[1]).resolve()
table=[int(x,16)&255 for x in (root/'programs/v10/rom.hex').read_text().split()]
bench=Path(__file__).resolve().parent
def read(p):return [int(x,16) for x in p.read_text().split()]
def boot(b):
    p=b.ljust(4096,b'\xa5')
    payload=b''.join(p[j:j+4][::-1] for j in range(0,len(p),4))
    return [128+int(x,16) for x in payload.hex()]+[144+int(x,16) for x in f'{binascii.crc_hqx(payload,65535):04x}']
def trap(n,half):
    instr=0x0062a023+(n<<7)-(0x1000 if half else 0)
    return boot(b''.join(x.to_bytes(4,'little') for x in [0x42b7,0x100313,instr,0x6f]))
stim=[];checks={};cases=[];widths=[];releases=[];spi={}
def send(ui,pad=0,n=1,live=1,rom=0):
    stim.extend([(live,ui,pad,rom)]*n)
def begin(label,code):
    assert len(code)==8196 and all((v>>4)==8+(i>=8192) for i,v in enumerate(code))
    j=len(stim)
    cases.append(dict(name=label,start=j,boot=hashlib.sha256(bytes(code)).hexdigest()))
    send(0,n=6,live=0);send(0,n=6)
    for value in code:send(value,rom=1)
    send(64)
    checks[j+12]=(1,0,0)
    checks[j+8208]=(81 if label!='bad_crc' else 97,0,0)
    return j
def finish(status,pad=0):
    checks[len(stim)]=(status,None,0)
    send(0,pad)
    cases[-1]['end']=len(stim)
    cases[-1]['status']=status
    print(cases[-1]['name'],len(stim)-cases[-1]['start'])
def test_edges():
    j=begin('limit_fault',read(suite/'table/boot.hex'))
    ext={}
    for line in (suite/'table/replay.log').read_text().splitlines():
        m=re.match(r'tick (\d+) PPE(\d) case (\d) active (\d) input (\w+)',line)
        if m:
            t,i,c,k,u=m.groups()
            if int(u,16):ext[int(t)]=int(u,16)
            if k=='1':widths.append((j+int(t),int(i),int(c)))
    assert len(ext)==8 and len(widths)==12
    while len(stim)-j<39500:send(0,ext.get(len(stim)-j+1,0))
    finish(193)
    begin('mail',read(suite/'mail/boot.hex'));send(0,n=4500);finish(193)
    j=begin('release',read(suite/'pad/boot.hex'))
    for line in (suite/'pad/replay.log').read_text().splitlines():
        m=re.search(r'tick\s+(\d+) leased=\s*(\d) PPE(\d) drive',line)
        if m:releases.append((j+int(m[1]),int(m[3])))
    assert len(releases)==8
    send(0,255,n=2100);finish(193,255)
    demos=read(suite/'align/demo.hex')
    for i,(name,st) in enumerate([('legal_wide',193),('bad_read',225),('sw_4015',208),('sw_4005',208)]):
        begin(name,demos[i*8196:(i+1)*8196]);send(0,n=130);finish(st)
    for n,half in [(5,True),(7,False)]:
        begin('sh_4005' if half else 'sw_4007',trap(n,half));send(0,n=130);finish(208)
    rejected=trap(5,False);rejected[-1]^=1
    begin('bad_crc',rejected);send(0,n=130);finish(97)

def fast(lo,hi):
    image=boot(bytes.fromhex((root/'test/fast.code').read_text()))
    begin(f'spi_{lo}_{hi}',image)
    def pins(w,n):send(w&255,w>>8,n)
    idle=0x249
    pins(idle,10100)
    def tx(words,bits,reply=None):
        pins(0,32)
        for bit in reversed(range(bits)):
            w=sum(((v>>bit)&1)<<(3*i+2) for i,v in enumerate(words))
            pins(w,lo);pins(w|(idle<<1),hi)
        if reply is not None:
            for bit in reversed(range(8)):
                pins(0,lo)
                target=sum((((v or 0)>>bit)&1)<<(4+i) for i,v in enumerate(reply))
                oe=sum((v is not None)<<(4+i) for i,v in enumerate(reply))
                for z in ([0,-1] if lo==6 else [0]):
                    spi[len(stim)+z]=(target,oe)
                pins(idle<<1,hi)
        pins(0,32);pins(idle,32)
        checks[len(stim)]=(None,None,0)
    tx([5]*4,8,[0]*4)
    tx([4,6,4,6],8);tx([5]*4,8,[0,2,0,2])
    tx([3,2]*2,7);tx([6<<8,4<<8]*2,16);tx([5]*4,8,[0,2,0,2])
    tx([6,4]*2,8);tx([5]*4,8,[2,0,2,0])
    for k in range(16):
        a=[(31*k+17*i)%128 for i in range(4)]
        tx([0x30000|t for t in a],24,[table[t] for t in a])
    tx([0x3007f,0x30080,0x30101,0x30000],24,[table[127],None,None,table[0]])
    tx([5]*4,8,[2,0,2,0]);tx([4]*4,8);tx([5]*4,8,[0]*4)
    tx([6]*4,8);tx([5]*4,8,[2]*4)
    pins(idle,2)
    cases[-1]['end']=len(stim)

test_edges()
fast(6,4);fast(5,4)
assert len(cases)==12
Path('sequence.txt').write_text(''.join(f'{live} {ui:02x} {pad:02x}\n' for live,ui,pad,rom in stim))
sp.run(['iverilog','-g2012','-s','model','-DSIM','-DPPE_PORTABLE_RAM','-o','golden.vvp',*sorted(root.glob('src/*.v')),bench/'golden.sv'],check=True)
sp.run(['vvp','-N','golden.vvp'],check=True)
v=Path('levels.txt').read_text().splitlines()
assert len(v)==len(stim)
obs=[tuple(bytes.fromhex(w)) for w in v]
for n,w in checks.items():
    assert all(t is None or t==s for t,s in zip(w,obs[n])),(n,w,obs[n])
for n,i,c in widths:
    assert obs[n-1][2]==0 and obs[n+3][2]==0 and obs[n+3][0]&12==8
    for u,d,e in obs[n:n+3]:assert u&12==4 and d&e==e==1<<i
for n,i in releases:
    assert obs[n][2]==1<<i and not obs[n+1][2] and all(t[1]&(1<<i) for t in obs[n:n+2])
for n,(d,e) in spi.items():
    assert (obs[n][1]&obs[n][2],obs[n][2])==(d,e),(n,d,e,obs[n])
# Every event checks the complete UO, data, OE words, even with OE low.
commands=[];nibbles=[]
for j,c in enumerate(cases):
    a,b=c['start'],c['end']
    words=[]
    for (live,ui,pad,rom),(u,d,e) in zip(stim[a:b],obs[a:b]):
        if rom:
            nibbles.append(ui&15)
            ui &= 240
        words.append((live<<41)|(rom<<40)|(pad<<32)|(ui<<24)|(u<<16)|(d<<8)|e)
    for w,g in itertools.groupby(words):
        count=len(list(g))
        assert 0<count<65536
        commands.append((count<<48)|w)
    commands[-1]|=1<<42
    c['commands']=len(commands)
commands[-1]|=1<<43
assert len(commands)<4096 and len(nibbles)<131072
def save(path,words,size,bits):
    assert size>=len(words)
    Path(path).write_text(''.join(f'{w:0{bits}x}\n' for w in words+[0]*(size-len(words))))
save('boot.hex',nibbles,131072,1)
save('table.hex',commands,4096,16)
meta=dict(cases=cases,stimulus_cycles=len(stim),directed_clocks=len(spi),commands=len(commands),
          edges=len(releases),pulses=len(widths),nibbles=len(nibbles),traces={k:hashlib.sha256(Path(k).read_bytes()).hexdigest() for k in ['boot.hex','table.hex','levels.txt','sequence.txt']})
Path('golden.json').write_text(json.dumps(meta,indent=2)+'\n')
print('PASS golden',len(stim),'cycles',len(commands),'events',len(spi),'SPI points')
