"""Compare the portable offline runner and public RTL signals at each modeled edge."""
import argparse
from collections import Counter
import io
from pathlib import Path
import random
import subprocess
import sys
import tempfile
from tools.workbench import Event,run,read_events,read_image,VCD
from tools.assembler import assemble
from tools.programs import uart_tx,i2c_write
from tools.i2c_recovery import bus_clear_image
from tools.resident import link
from verification.engine_sim import Engine

ROOT=Path(__file__).resolve().parents[1]


class Mirror:
    def __init__(self,library):self.d=Engine(library);self.edges=0
    def tick(self,rst,valid,cmd,arg,mask,value,bias,packed,pre):
        d=self.d
        # The Verilator bridge ANDs environmental lows with enabled DUT levels.
        # An undriven biased-low lane becomes high externally when the core drives it.
        peer=240|((value&mask)|((bias|pre.oe)&~mask&15));d.pins(peer)
        if not rst:d.reset()
        elif valid:d.cmd(cmd,arg)
        else:d.step()
        actual=d.state|((d.fifo>>8)<<27)|((d.fifo&255)<<35)
        assert actual==packed,(self.edges,pre.cycle,pre.pc,f'{actual:x}',f'{packed:x}',(rst,valid,cmd,arg,peer))
        self.edges+=1


def random_strobe(rng,byte,filtered):
    e={0:Event(6,0)};n=rng.randrange(4,15)
    for i in range(8):
        bit=((byte>>i)&1)*2
        e[n]=Event(6,bit);n+=rng.randrange(2,6)
        e[n]=Event(6,bit|4);n+=rng.randrange(8 if filtered else 4,15)
        e[n]=Event(6,bit);n+=rng.randrange(8,17)
    return e


def campaign(library,rounds,isa):
    counts=Counter();mirror=Mirror(library);rng=random.Random(0xb311ca)
    def case(label,words,events,expected,result=None,**opts):
        r=run(words,events,mirror=mirror.tick,isa=isa,**opts)
        assert r.status==expected,(label,r)
        if result is not None:assert r.result==result,(label,r)
        counts[label]+=1;return r
    example=ROOT/'programs/workbench/strobe.ppe';words=read_image(example)
    static=read_events(ROOT/'programs/workbench/strobe_a6.csv');states=[]
    def tap(j,high,s):
        if high:states.append((j,s.oe,s.out))
    ref=case('shipped_strobe',words,static,'done',0xa6,od=1,sink=tap);assert ref.cycles==137
    ack=[t for t,oe,data in states if oe==1 and data==0]
    assert len(ack)==5 and ack==list(range(min(ack),max(ack)+1))
    for i in range(rounds):
        b=i%256 if i<256 else rng.randrange(256);q=bool(i&1)
        case('arbitrary_sensor',words,random_strobe(rng,b,q),'done',b,od=1,qualify=4 if q else 0)
    incomplete={k:v for k,v in static.items() if k<100}
    case('missing_strobe',words,incomplete,'fault',0,od=1)
    case('never_release_strobe',words,{0:Event(6,6)},'fault',0,od=1,qualify=4)
    for bias in (0,3,7,15):
        case('pushpull_uart',uart_tx(115200),{},'done',0,limit=5000,data=0x69,bias=bias)
    case('ordinary_i2c_nack',i2c_write(),{},'fault',0,od=3)
    case('idle_i2c_clear',bus_clear_image(400),{},'done',0,od=3,qualify=3)
    # At one full RX queue plus simultaneous host pop, test pre-edge FIFO policy.
    q=assemble('TXGET FOREVER\nTXBIT 0,LSB\nRXPUT 5\nRXPUT 5\nRXPUT 5\nEND')
    r=case('fifo_backpressure',q,{3:Event(action='push',argument=0x63),8:Event(action='pop')},'done')
    assert r.popped==[0] and r.rx_fifo==[0,0]
    r=case('empty_fifo_pop',q,{0:Event(action='pop')},'fault');assert not r.popped
    r=case('forever_budget',assemble('DRIVE 1,1,1\nTXGET FOREVER\nEND'),{},'timeout',limit=18)
    assert r.cycles==18 and r.oe==1
    for a,exp in [('park','idle'),('reset','idle'),('abort','fault')]:
        r=case(a,assemble('DRIVE 1,1,1\nTXGET FOREVER\nEND'),{6:Event(action=a)},exp)
        assert r.oe==0
    words2,seg=link([('padding','FAIL\n'*183),('hi','COUNT 3\nloop: SAMPLE 2,LSB\nLOOP loop\nEND')])
    case('upper_window',words2,{0:Event(4,4)},'done',0xe0,window=(183,186))
    case('illegal_opcode',[0xe002],{},'fault')
    # Conflicting active drives should stop the workbench as soon as they overlap.
    r=case('contention',assemble('DRIVE 2,2,2\nEND'),{0:Event(2,0)},'contention')
    assert r.contentions==2 and r.cycles==1
    # Verify compatible wired-low sharing, release and a weak idle-low bias.
    case('shared_low',assemble('DRIVE 1,0,1\nDELAY 5\nDRIVE 1,1,1\nEND'),{0:Event(1,0)},'done',0,od=1,bias=0)
    r=case('bad_open_drain_peer',assemble('DRIVE 1,0,1\nEND'),{0:Event(1,1)},'contention',od=1)
    assert r.contentions==1
    if isa=='v6':
        from experiments.forward.check_services import UartCapture
        echo=read_image(ROOT/'programs/uart_echo.ppe',isa='v6')
        for b in (0,1,0x55,0xaa,0x69,0x80,0x81,0xff):
            events={0:Event(2,2)};n=16
            for bit in [0]+[(b>>k)&1 for k in range(8)]+[1]:
                events[n]=Event(2,bit*2);n+=rng.randrange(426,442)
            cap=UartCapture(0)
            def see(j,high,s):
                if high:cap.see(j+1,s.out|(s.oe<<8))
            r=case('autonomous_uart',echo,events,'done',b,data=b^0xd3,limit=10000,sink=see)
            cap.check(b,434,r.cycles)
        p=ROOT/'programs/workbench'
        cap=UartCapture(2)
        def see_sensor(j,high,s):
            if high:cap.see(j+1,s.out|(s.oe<<8))
        r=case('autonomous_sensor_uart',read_image(ROOT/'programs/sensor_uart.ppe',isa='v6'),read_events(p/'sensor_b6.csv'),
               'done',0xb6,data=0x27,od=3,limit=15000,sink=see_sensor)
        cap.check(0xb6,434,r.cycles)
    else:
        case('later_opcode_rejected',[0xa101,0],{},'fault')
    mirror.d.close();print('PASS workbench RTL differential',dict(counts),'total',sum(counts.values()),'matched edges',mirror.edges)
    return counts,mirror.edges


def cli():
    with tempfile.TemporaryDirectory() as td:
        x=Path(td);source=ROOT/'programs/workbench/strobe.ppe';csv=ROOT/'programs/workbench/strobe_a6.csv'
        cmd=[sys.executable,'-B','-m','tools.workbench',str(source),'--events',str(csv),'--open-drain','1','--max-cycles','300']
        def call(flags,want):
            p=subprocess.run(cmd+flags,cwd=ROOT,capture_output=True,text=True)
            assert p.returncode==want,(p.returncode,p.stdout,p.stderr)
            return p
        out=x/'s.vcd';call(['--vcd',str(out),'--expect','0xa6'],0)
        data=out.read_text();assert 'gpio_drive' in data and 'bzzzz' in data and data.endswith('\n')
        call(['--expect','0x61'],5);call(['--max-cycles','4'],3)
        call(['--vcd',str(source)],1)
        for content in ('cycle,mask,value\n-1,1,0','cycle,mask,value\n1,1,2','cycle,x\n0,hi',
                        'cycle,mask,value\n0,1,0\n0,0,0','cycle,action,argument\n0,push,999'):
            bad=x/'bad.csv';bad.write_text(content+'\n');call(['--events',str(bad)],1)
        # A real wave reader must accept the file if the optional utility exists.
        import shutil
        converter=shutil.which('vcd2fst')
        if converter:subprocess.run([converter,str(out),str(x/'s.fst')],check=True,capture_output=True)
        print('PASS workbench CLI, VCD, five malformed CSV cases and distinct result/timeout statuses',
              'with vcd2fst' if converter else '(external VCD reader unavailable)')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--library',type=Path,default=Path('runs/verification/suite-v6/v6/engine/engine.so'))
    p.add_argument('--isa',choices=['v5','v6'],default='v6')
    p.add_argument('--rounds',type=int,default=256)
    a=p.parse_args();campaign(a.library,a.rounds,a.isa);cli()


if __name__=='__main__':main()
