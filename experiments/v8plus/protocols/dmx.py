"""DMX512 TX through C+ with a digital level decoder. No RS-485 transceiver."""
from run import OUT, ROOT, HERE, SDK, assembler, binascii, random, sha, sp, json
from l2 import tick
from tools.programs import delays

LAB=OUT.parent/'dmx'
SEED=0x512C


def source(n):
    assert 1<=n<=512
    # Each call consumes one byte after the fixed null start code.
    lines=['DRIVE 1,1,1',delays(62000),'DRIVE 1,0,1',delays(4799),
           'DRIVE 1,1,1','DELAY 997','TXIMM 0','CALL slot']
    if n>=4:
        lines+=['COUNT '+str(n//4),'group:']+['TXGET 512','CALL slot']*4+['LOOP group']
    lines+=['TXGET 512','CALL slot']*(n%4)
    # Even a short frame leaves over 1.2 ms between breaks.
    lines+=[delays(62000),'END','slot:','DRIVE 1,0,1','DELAY 199']
    lines+=['TXBIT 0,LSB','DELAY 199']*8
    lines+=['DRIVE 1,1,1','DELAY 399','RET']
    return '\n'.join(lines)+'\n'


def build(d,payload,inject):
    src=source(len(payload))
    (d/'tx.ppe').write_text(src)
    words=assembler.assemble(src,encoder=assembler.encode_v6,limit=256)
    crc=binascii.crc_hqx(b''.join(i.to_bytes(2,'big') for i in words),65535)
    (d/'frame.hpp').write_text(
        'static constexpr u16 words[]={'+','.join(map(str,words))+'};\n'
        'static constexpr Image program={words,'+str(len(words))+','+str(crc)+'};\n'
        'static constexpr u8 payload[]={'+','.join(map(str,payload))+'};\n'
        'static constexpr bool inject='+str(int(inject))+';\n')
    sp.run(['riscv64-unknown-elf-g++','-march=rv32i','-mabi=ilp32','-Os','-ffreestanding','-nostdlib',
            '-fno-exceptions','-fno-rtti','-fno-threadsafe-statics','-msmall-data-limit=0','-fno-use-cxa-atexit',
            '-Wall','-Wextra','-Werror','-DHARTS=1','-DLANES=4','-I',SDK,'-I',d,'-T',SDK/'rv.ld',
            SDK/'crt.S',HERE/'dmx.cpp','-o',d/'firmware.elf'],check=True,cwd=d)
    sp.run(['riscv64-unknown-elf-objcopy','-O','binary',d/'firmware.elf',d/'firmware.bin'],check=True)
    data=(d/'firmware.bin').read_bytes()
    assert len(data)<=3584
    boot=data.ljust(4096,b'\xa5')
    (d/'boot.bin').write_bytes(boot)
    wire=b''.join(boot[i:i+4][::-1] for i in range(0,4096,4))
    return wire+binascii.crc_hqx(wire,65535).to_bytes(2,'big'),len(words)


def decode(samples):
    # Recover boundaries from the observed wire, independently of the program counter.
    start=samples.index(0)
    high=samples.index(1,start)
    first=samples.index(0,high)
    assert high-start>=4600 and first-high>=600
    pos=first
    received=bytearray()
    while pos<len(samples):
        slot=samples[pos:pos+2200]
        assert len(slot)==2200 and slot[:200]==bytes(200) and slot[1800:]==b'\1'*400
        symbols=[slot[j:j+200] for j in range(200,1800,200)]
        assert all(s==s[:1]*200 for s in symbols)
        received.append(sum(s[100]<<i for i,s in enumerate(symbols)))
        pos=samples.find(0,pos+2200)
        if pos<0:break
    assert received[0]==0
    return start,high-start,first-high,received[1:]


def run(n,payload,inject):
    d=LAB/f'{n}-{int(inject)}'
    d.mkdir(exist_ok=True)
    cmds,words=build(d,payload,inject)
    for rst in (0,0,1,1,1,1):assert tick(rst,0,255)&0xff00==0
    for i,b in enumerate(cmds):
        for nib in (b>>4,b&15):
            status=tick(1,(128 if i<4096 else 144)|nib,255)
            assert not status&0xa0ff00
    assert status>>16==0x51 and tick(1,64,255)>>16==0xc0
    episodes=[]
    driven=False
    fault=False
    for k in range(1,3_000_000):
        raw=tick(1,0,255)
        status=raw>>16
        oe=raw>>8&255
        assert oe in (0,1) and status&0xf0==0xc0,(k,hex(raw))
        if status&8 and (oe or driven):fault=True
        if oe:
            if not driven:begin=k;samples=bytearray()
            samples.append(raw&1)
        elif driven:
            offset,brk,mab,values=decode(samples)
            trunc=inject and not episodes
            assert values==payload[:n-int(trunc)] and fault==trunc,(k,values,payload,trunc,fault)
            episodes.append(dict(break_start=begin+offset,break_length=brk,mark=mab,slots=len(values),fault=fault))
            (d/f'wire{len(episodes)}.bin').write_bytes(samples)
            fault=False
        driven=bool(oe)
        if status&1:break
    assert status==0xc1 and not driven and len(episodes)==2
    gap=episodes[1]['break_start']-episodes[0]['break_start']
    assert 60200<=gap<=50_000_000
    print(n,inject,k,gap,episodes,flush=True)
    return dict(slots=n,starve=inject,clocks=k,break_spacing=gap,words=words,frames=episodes,
                hashes={p:sha(d/p) for p in ('tx.ppe','frame.hpp','boot.bin','wire1.bin','wire2.bin')})


if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    sp.run(['sha256sum','-c',OUT/'rtl.sha256'],cwd=ROOT,check=True)
    LAB.mkdir(exist_ok=True)
    rng=random.Random(SEED)
    results=[]
    for length,starve in [(1,False),(512,False),(7,True),(32,False),(73,False),(151,False)]:
        payload=bytes(rng.randrange(256) for _ in range(length))
        results.append(run(length,payload,starve))
    (LAB/'results.json').write_text(json.dumps(dict(seed=SEED,results=results),indent=2)+'\n')
