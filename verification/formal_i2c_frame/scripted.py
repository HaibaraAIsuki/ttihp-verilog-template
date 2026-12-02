"""Build a symbolically checked I²C trace from independently decoded wire transactions.

For each of 16 independent data bits, collect the public response to a one-hot
word as well as a zero baseline. Compress these measured Boolean expressions
and ask BMC whether *any* data/response pair departs from them. The symbolic
check is what validates the linear model for the remaining 65,519 pairs.
"""
import argparse
import hashlib
from itertools import groupby
from pathlib import Path
import subprocess
from tools.programs import i2c_source
from tools.assembler import assemble
from verification.i2c_peer import i2c_transfer
from verification.engine_sim import Engine


class Capture:
    def __init__(self,d):self.d=d;self.active=False;self.peer=255;self.trace=[]
    @property
    def time(self):return self.d.time
    @property
    def state(self):return self.d.state
    def pins(self,v):self.peer=v;self.d.pins(v)
    def start(self,data):
        self.d.start(data);self.active=True
    def step(self,n,watch=False):
        if not self.active:return self.d.step(n,watch)
        old=self.d.state
        for _ in range(n):
            self.trace.append((self.peer, self.d.state))
            self.d.step()
            if watch and self.d.state!=old:break
        return self.d.state


def one(d,words,write,reply,read,nack,stretch,where,filtered,khz):
    d.load(words,0x33 if filtered else 3);c=Capture(d)
    i2c_transfer(c,register=write,reply=reply,address=0x52,read=read,khz=khz,
                 nack=nack,stretch_at=where,stretch=stretch,graceful=True,
                 stretch_limit=506 if filtered else 509)
    c.trace.append((c.peer,c.state))
    return [(p<<27)|s for p,s in c.trace]


def build(d,kw,words,jitter=0):
    baseline=one(d,words,0,0,**kw)
    bits=[]
    for i in range(16):
        q=one(d,words,1<<i if i<8 else 0,1<<(i-8) if i>=8 else 0,**kw)
        assert len(q)==len(baseline),(len(q),len(baseline))
        bits.append([b^v for b,v in zip(baseline,q)])
    refs=list(zip(baseline,*bits))
    text=[];start=0
    if jitter:
        prev=None
        for tick,row in enumerate(refs):
            expr=tuple((x>>28)&1 for x in row)
            if prev is not None and expr!=prev:
                # Only vary target data during an actual, known-low SCL interval.
                # Its eight data bits and ACK changes all occur on a falling edge.
                stop=tick+jitter
                assert stop<len(refs) and all(rr[0]&(1<<8) for rr in refs[tick:stop]), (tick,stop)
                text.append(f"if(t>={tick} && t<{stop}) slop=1;")
            prev=expr
    for group,entries in groupby(refs):
        length=sum(1 for _ in entries)
        expr=f"35'h{group[0]:x}"
        for i,val in enumerate(group[1:]):
            if val:expr+=f" ^ ({{35{{symbol[{i}]}}}} & 35'h{val:x})"
        text.append(f"if(t>={start} && t<{start+length}) reference={expr};")
        start+=length
    return '\n'.join(text)+'\n',start,len(text)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--read',action='store_true');p.add_argument('--filtered',action='store_true')
    p.add_argument('--nack',type=int,choices=range(-1,3),default=-1)
    p.add_argument('--khz',type=int,choices=(100,400),default=400)
    p.add_argument('--jitter',type=int,choices=range(46),default=0,
                   help='arbitrary external SDA chatter for this many low-phase clocks after target transitions')
    p.add_argument('--compact-memory',action='store_true',
                   help='prove address/data of every upload write and specialize verified initialized words')
    p.add_argument('--solver',choices=['btor','abc'],default='btor')
    p.add_argument('--stretch',type=int,choices=range(507),default=0)
    p.add_argument('--stretch-at',type=int,choices=range(1,41),default=12)
    p.add_argument('--core',type=Path,default=Path('experiments/pad_release/ppe_engine.v'))
    p.add_argument('--library',type=Path,default=Path('runs/verification/suite/v4d/engine/engine.so'))
    p.add_argument('--mutant',choices=['none','address','order','short','nostop'],default='none')
    p.add_argument('--task',choices=['bmc','cover'],default='bmc')
    p.add_argument('--out',type=Path,default=Path('runs/verification/i2c-scripted-formal'))
    a=p.parse_args();root=Path(__file__).resolve().parents[2]
    if not a.read and a.nack==2:p.error('write has two ACK slots')
    if a.mutant=='order' and not a.read:p.error('order needs read')
    source=i2c_source(a.read,0x52,a.khz);words=assemble(source)
    d=Engine(a.library)
    try:
        table,length,records=build(d,dict(read=a.read,nack=a.nack,stretch=a.stretch,where=a.stretch_at,
                                          filtered=a.filtered,khz=a.khz),words,a.jitter)
    finally:d.close()
    mutants={'address':('TXIMM 164','TXIMM 166'),'order':('SAMPLE 1, MSB','SAMPLE 1, LSB'),
        'short':('DELAY 69','DELAY 49'),'nostop':('DRIVE 2, 2, 2\nWAIT 1, 1, 512','DRIVE 2, 0, 2\nWAIT 1, 1, 512')}
    if a.mutant!='none':
        x,y=mutants[a.mutant];assert x in source;words=assemble(source.replace(x,y))
    tag=f'{a.core.parent.name}-{"read" if a.read else "write"}-{a.khz}-n{a.nack}-s{a.stretch}at{a.stretch_at}-f{int(a.filtered)}-{a.mutant}'
    if a.jitter:tag+=f'-j{a.jitter}'
    if a.solver!='btor':tag+='-'+a.solver
    if a.compact_memory:tag+='-rom'
    out=(a.out/tag).resolve();out.mkdir(parents=True,exist_ok=True)
    (out/'wave.vh').write_text(table)
    (out/'image.vh').write_text(''.join(f"6'd{i}: image=16'h{w:04x};\n" for i,w in enumerate(words)))
    target=len(words)+5+length+4
    print(f'17 scored basis frames, {length} data clocks, {records} segments, {target} BMC steps',flush=True)
    print(hashlib.sha256(table.encode()).hexdigest(),flush=True)
    memory=Path(__file__).resolve().with_name('uploaded_rom.sv')
    read=(f'read -formal -sv -D WORDS={len(words)} uploaded_rom.sv\nread_verilog ppe_sample_filter.v ppe_engine.v'
          if a.compact_memory else 'read_verilog -D PPE_PORTABLE_RAM ppe_sample_filter.v ppe_engine.v')
    sby=f"""[options]
mode {a.task}
depth {target}
[engines]
{'btor btormc' if a.solver=='btor' else 'abc bmc3'}
[script]
{read}
read -formal -sv -D WORDS={len(words)} -D LENGTH={length} -D FILTER={int(a.filtered)} scripted.sv
prep -flatten -top i2c_scripted
[files]
{a.core.resolve()}
{root/'experiments/filter/ppe_sample_filter.v'}
{Path(__file__).resolve().with_name('scripted.sv')}
{out/'image.vh'}
{out/'wave.vh'}
{str(memory) if a.compact_memory else ''}
"""
    cfg=out/(a.task+'.sby');cfg.write_text(sby)
    subprocess.run(['sby','-f','-d',str(out/a.task),str(cfg)],check=True)


if __name__=='__main__':main()
