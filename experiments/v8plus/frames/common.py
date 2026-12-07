"""Shared C+ public-pin execution for synchronous profiles."""
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
sys.path.insert(0,str(HERE.parent/'protocols'))
from run import OUT,SDK,Pins,compact,assembler,sha,sp,random,binascii,json
from l2 import tick
LAB=ROOT/'runs/v8plus/frames'


def array(name,data,kind='u8'):
    return 'static constexpr '+kind+' '+name+'[]={'+','.join(map(str,data))+'};\n'


def compile_boot(d,source,images,extra):
    header=extra
    for name,text in images.items():
        (d/(name+'.ppe')).write_text(text)
        w=assembler.assemble(text,encoder=assembler.encode_v6,limit=256)
        crc=binascii.crc_hqx(b''.join(i.to_bytes(2,'big') for i in w),65535)
        header+=array(name+'_words',w,'u16')+f'static constexpr Image {name}={{{name}_words,{len(w)},{crc}}};\n'
    (d/'profile.hpp').write_text(header)
    sp.run(['riscv64-unknown-elf-g++','-march=rv32i','-mabi=ilp32','-Os','-ffreestanding','-nostdlib',
            '-fno-exceptions','-fno-rtti','-fno-threadsafe-statics','-msmall-data-limit=0','-fno-use-cxa-atexit',
            '-Wall','-Wextra','-Werror','-fstack-usage','-DHARTS=1','-DLANES=4','-I',SDK,'-I',d,'-T',SDK/'rv.ld',
            SDK/'crt.S',HERE/(source+'.cpp'),'-o',d/'fw.elf'],check=True,cwd=d)
    sp.run(['riscv64-unknown-elf-objcopy','-O','binary',d/'fw.elf',d/'fw.bin'],check=True)
    data=(d/'fw.bin').read_bytes()
    assert len(data)<=3584
    boot=data.ljust(4096,b'\xa5')
    (d/'boot.bin').write_bytes(boot)
    wire=b''.join(boot[i:i+4][::-1] for i in range(0,4096,4))
    return wire+binascii.crc_hqx(wire,65535).to_bytes(2,'big')


def execute(name,i,images,extra,peers):
    d=LAB/f'{name}_{i}'
    d.mkdir(parents=True,exist_ok=True)
    cmds=compile_boot(d,name,images,extra)
    for rst in (0,0,1,1,1,1):assert not tick(rst,0,255)&0xff00
    for j,b in enumerate(cmds):
        for nib in (b>>4,b&15):
            raw=tick(1,(128 if j<4096 else 144)|nib,255)
            assert not raw&0xa0ff00
    assert raw>>16==0x51 and tick(1,64,255)>>16==0xc0
    t=Pins()
    records=[]
    prev=0
    idx=-1
    for n in range(1,5_000_001):
        raw=tick(1,0,t.signal)
        status=raw>>16
        assert not raw&0xaa00 and status&0xd0==0xc0,(name,n,hex(raw))
        t.state=compact(raw)|(compact(raw>>8)<<8)
        t.time=n
        if status&4 and not prev&4:
            idx+=1
            peer=peers[idx]
            start=n
        if (status|prev)&4:peer.apply(t)
        if not status&4:
            assert not t.state
            t.pins(255)
            if prev&4:
                records.append(dict(start=start,clocks=n-start,fault=bool(status&8),peer=peer.check()))
        if status&0x21:break
        prev=status
    assert status==0xc1 and len(records)==len(peers),(name,n,idx,hex(status),records[-1:])
    out=dict(clocks=n,boot=sha(d/'boot.bin'),profile=sha(d/'profile.hpp'),size=(d/'fw.bin').stat().st_size,transactions=records)
    (d/'result.json').write_text(json.dumps(out,indent=2)+'\n')
    print(name,i,n,len(records),flush=True)
    return out


def run(name,seed,generator):
    if not __debug__:raise RuntimeError('assertions required')
    sp.run(['sha256sum','-c',OUT/'rtl.sha256'],cwd=ROOT,check=True)
    assert sha(OUT/'cplus.so')==json.loads((OUT/'results.json').read_text())['inputs'][str((OUT/'cplus.so').relative_to(ROOT))]
    records=[execute(name,i,*case) for i,case in enumerate(generator(random.Random(seed)))]
    (LAB/(name+'.json')).write_text(json.dumps(dict(seed=seed,cases=records),indent=2)+'\n')
