"""Assemble and run a PPE-1 image against clock-indexed external pin events."""
import argparse
import csv
from dataclasses import asdict,dataclass
import json
from pathlib import Path
from contextlib import ExitStack
from formal.engine_model import Engine
from tools.assembler import assemble
from tools.resident import encode_v4
from tools.host import image_crc,read_hex


ACTIONS={'':0,'push':8,'pop':9,'stop':12,'abort':6,'park':11,'reset':0}
STATES={'idle':0,'running':1,'done':2,'fault':4}


def number(s):
    try:return int(s,0)
    except (TypeError,ValueError):raise ValueError(f'invalid integer {s!r}') from None


@dataclass(frozen=True)
class Event:
    mask: int | None = None
    value: int | None = None
    action: str = ''
    argument: int = 0


def read_events(path):
    if path is None:return {}
    with Path(path).open(newline='') as f:
        reader=csv.DictReader(f)
        fields=reader.fieldnames or []
        allowed={'cycle','mask','value','action','argument'}
        if 'cycle' not in fields or set(fields)-allowed or len(fields)!=len(set(fields)):
            raise ValueError('CSV needs cycle and optional mask,value,action,argument columns')
        if ('mask' in fields)!=('value' in fields):
            raise ValueError('mask and value columns must appear together')
        events={};prior=-1
        for line,row in enumerate(reader,2):
            try:
                if None in row or any(x is None for x in row.values()):raise ValueError('wrong field count')
                row={k:v.strip() for k,v in row.items()}
                cycle=number(row['cycle'])
                if cycle<=prior:raise ValueError('cycles must be nonnegative, unique and increasing')
                ms,vs=row.get('mask',''),row.get('value','')
                if bool(ms)!=bool(vs):raise ValueError('set both mask and value, or leave both blank')
                mask,value=(number(ms),number(vs)) if ms else (None,None)
                if mask is not None and not(0<=mask<=15 and 0<=value<=15 and not(value&~mask)):
                    raise ValueError('use four-bit masks and assign values only on enabled lanes')
                action=row.get('action','').lower()
                if action not in ACTIONS:raise ValueError(f'unknown host action {action!r}')
                arg=row.get('argument','')
                if (action=='push') != bool(arg):raise ValueError('only push requires an argument')
                arg=number(arg) if arg else 0
                if not 0<=arg<=255:raise ValueError('push byte outside 0..255')
                events[cycle]=Event(mask,value,action,arg);prior=cycle
            except ValueError as exc:raise ValueError(f'{path}, line {line}: {exc}') from None
    return events


def read_image(path,isa="v6"):
    path=Path(path)
    if path.suffix.lower()=='.hex':
        words=read_hex(path)
        if not 1<=len(words)<=256 or any(not 0<=w<=65535 for w in words):
            raise ValueError('hex file must contain 1..256 unsigned 16-bit words')
        return words
    if isa=="v6":
        from tools.resident import encode_v6
        encoder=encode_v6
    elif isa=="v5":encoder=encode_v4
    else:raise ValueError("unknown ISA profile")
    return assemble(path.read_text(),encoder=encoder,limit=256)


def resolved(out,oe,mask,value,bias):
    conflict=oe&mask&(out^value)&15
    # Both drivers agreeing is a defined digital value. A disagreement is
    # reported separately and prevents advancing the model.
    level=((out&oe&~mask)|(value&mask&~oe)|(out&value&oe&mask)|(bias&~(oe|mask)))&15
    return level,conflict


@dataclass
class Snapshot:
    cycle:int; pc:int; word:int; out:int; oe:int; pins:int; external_mask:int
    external_value:int; result:int; state:str; tx_count:int; rx_count:int
    rx_head:int; fault_lanes:int=0


@dataclass
class Result:
    status:str; cycles:int; result:int; pc:int; last_pc:int|None; last_word:int|None
    out:int; oe:int; pins:int; tx_fifo:list; rx_fifo:list; popped:list
    unconsumed_events:int; contentions:int


class VCD:
    signals=[('clock',1),('pc',9),('word',16),('out',4),('oe',4),('gpio_drive',4),
             ('pins',4),('external_mask',4),('external_value',4),('result',8),
             ('state',3),('tx_count',2),('rx_count',2),('rx_head',8),('fault_lanes',4)]
    def __init__(self,f,hz):
        if not 1<=hz<=500_000_000_000:raise ValueError('clock frequency must allow two distinct picosecond timestamps')
        self.f=f;self.hz=hz;self.last={}
        f.write('$version PPE-1 public workbench $end\n$timescale 1ps $end\n$scope module ppe $end\n')
        for i,(name,w) in enumerate(self.signals):f.write(f'$var wire {w} {chr(33+i)} {name} $end\n')
        f.write('$upscope $end\n$enddefinitions $end\n')
    def sample(self,cycle,high,s):
        # Round each absolute half-cycle independently to avoid accumulating drift.
        tm=((2*cycle+high)*10**12+self.hz)//(2*self.hz)
        self.f.write(f'#{tm}\n')
        for i,(name,w) in enumerate(self.signals):
            if name=='clock':v=str(high)
            elif name=='gpio_drive':
                v=''.join(str((s.out>>k)&1) if s.oe&(1<<k) else 'z' for k in reversed(range(4)))
            elif name=='state':v=f'{STATES[s.state]:03b}'
            elif name=='pins':
                v=''.join('x' if s.fault_lanes&(1<<k) else str((s.pins>>k)&1) for k in reversed(range(4)))
            else:v=f'{getattr(s,name):0{w}b}'
            if self.last.get(name)!=v:
                mark=chr(33+i)
                self.f.write(v+mark+'\n' if w==1 else 'b'+v+' '+mark+'\n')
                self.last[name]=v


def run(words,events,*,limit=100000,data=0,od=0,qualify=0,bias=15,window=None,
        sink=None,mirror=None,isa="v6"):
    """Use the checked V4d/V5 or V6 model. No serial-host timing."""
    if not 1<=limit<=10_000_000:raise ValueError('cycle budget must be within 1..10000000')
    if any(not 0<=x<=15 for x in (od,qualify,bias)) or not 0<=data<=255:raise ValueError('lane mask or data outside range')
    if not 1<=len(words)<=256 or any(not 0<=w<=65535 for w in words):raise ValueError('invalid image')
    first,last=window or (0,len(words)-1)
    if not 0<=first<=last<len(words):raise ValueError('window outside image')
    if isa not in ("v5","v6"):raise ValueError("unknown ISA profile")
    m=Engine(8 if isa=="v6" else 7)
    zero=events.get(0,Event())
    ext_mask=0 if zero.mask is None else zero.mask
    ext_value=0 if zero.value is None else zero.value
    def visible(idx):
        pins,conf=resolved(m.out,m.oe,ext_mask,ext_value,bias)
        return Snapshot(idx,m.pc,words[m.pc] if 0<=m.pc<len(words) else 0,m.out,m.oe,
            pins,ext_mask,ext_value,m.result,m.state,len(m.txq),len(m.rxq),m.rxq[0] if m.rxq else 0,conf)
    def tick(idx,rst,cmd,argument,valid=True):
        before=visible(idx)
        packed=m.tick(rst,valid,cmd,argument,before.pins)
        if mirror:mirror(rst,valid,cmd,argument,ext_mask,ext_value,bias,packed,before)
    # Command port boot. A cycle-zero external level is stable before execution.
    # The public serial adapter's 24-bit frames are simulated in other tests.
    tick(-1,0,0,0);tick(-1,1,1,0)
    for w in words:tick(-1,1,2,w)
    tick(-1,1,13,image_crc(words));tick(-1,1,10,(last<<8)|first)
    tick(-1,1,3,(qualify<<4)|od);tick(-1,1,4,data)
    for _ in range(8):tick(-1,1,0,0,False)
    tick(-1,1,5,len(words))
    if m.state!='running':raise RuntimeError('model rejected setup')
    spent=0;popped=[];consumed=0;previous_pc=offending=None;status='timeout';conf=0
    for j in range(limit):
        ev=events.get(j)
        if ev:
            consumed+=1
            if ev.mask is not None:ext_mask,ext_value=ev.mask,ev.value
        else:ev=Event()
        pre=visible(j)
        if sink:sink(j,0,pre)
        if pre.fault_lanes:
            status='contention';conf=pre.fault_lanes;break
        if ev.action=='pop' and m.rxq:popped.append(m.rxq[0])
        previous_pc,offending=pre.pc,pre.word
        tick(j,int(ev.action!='reset'),ACTIONS[ev.action],ev.argument,bool(ev.action) and ev.action!='reset')
        spent+=1
        post=visible(j)
        if sink:sink(j,1,post)
        if post.fault_lanes:
            status='contention';conf=post.fault_lanes;break
        if m.state!='running':
            status=m.state;break
    v=visible(spent)
    return Result(status,spent,m.result,m.pc,previous_pc,offending,v.out,v.oe,v.pins,list(m.txq),list(m.rxq),
                  popped,len(events)-consumed,conf)


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('program',type=Path,help='assembly source or .hex word list')
    p.add_argument('--isa',choices=('v5','v6'),default='v6',help='select V6 (default) or V4d/V5 compatibility')
    p.add_argument('--events',type=Path,help='clock-indexed external pins and optional host commands')
    p.add_argument('--max-cycles',type=int,default=100000)
    p.add_argument('--data',type=number,default=0);p.add_argument('--open-drain',type=number,default=0)
    p.add_argument('--filter',type=number,default=0,help='input filter lane mask')
    p.add_argument('--bias',type=number,default=15,help='logical bias on four undriven lanes')
    p.add_argument('--window',type=number,nargs=2,metavar=('FIRST','LAST'))
    p.add_argument('--clock-hz',type=int,default=50000000,help='VCD clock scale, default 50 MHz')
    p.add_argument('--vcd',type=Path);p.add_argument('--json',action='store_true',help='machine-readable result')
    p.add_argument('--expect',type=number,help='require DONE with this result byte')
    a=p.parse_args(argv)
    try:
        if a.expect is not None and not 0<=a.expect<=255:raise ValueError('expected byte outside range')
        if a.vcd and a.vcd.resolve() in {z.resolve() for z in (a.program,a.events) if z}:
            raise ValueError('VCD output must differ from input files')
        words=read_image(a.program,a.isa);events=read_events(a.events)
        with ExitStack() as stack:
            writer=VCD(stack.enter_context(a.vcd.open('w')),a.clock_hz) if a.vcd else None
            r=run(words,events,limit=a.max_cycles,data=a.data,od=a.open_drain,qualify=a.filter,
                  bias=a.bias,window=a.window,isa=a.isa,sink=writer.sample if writer else None)
        if a.json:print(json.dumps(asdict(r),sort_keys=True))
        else:
            word='none' if r.last_word is None else f'0x{r.last_word:04x}'
            print(f'{r.status.upper()} after {r.cycles} execution clocks. Result 0x{r.result:02x}, last PC {r.last_pc}, last word {word}.')
            print(f'Driven lanes 0x{r.oe:x}, pins 0x{r.pins:x}, RX queue {r.rx_fifo}, popped {r.popped}.')
            if r.contentions: print(f'Opposite active drivers on lanes 0x{r.contentions:x}.')
            if r.unconsumed_events: print(f'{r.unconsumed_events} later CSV events were not consumed.')
        if r.status!='done':return {'timeout':3,'contention':4,'fault':2,'idle':6}[r.status]
        return 5 if a.expect is not None and r.result!=a.expect else 0
    except (OSError,ValueError) as exc:
        p.exit(1,f'{p.prog}: {exc}\n')


if __name__=='__main__':raise SystemExit(main())
