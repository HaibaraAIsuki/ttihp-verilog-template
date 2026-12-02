"""Exercise the shipped V6 receive-and-reply programs through the complete TT port."""
import argparse
from pathlib import Path
from tools.host import CheckedHost, DONE, FAULT, image_crc
from tools.resident import link
from verification.top_sim import Top
from verification.resident_system import Passive, I2C
from experiments.forward.check_services import UartCapture

ROOT=Path(__file__).resolve().parents[1]


class Echo:
    def __init__(self):self.events=[];self.rx=1;self.out=UartCapture(0)
    def send(self,t,byte,good):
        now=t.time+13
        for j,b in enumerate([0]+[(byte>>k)&1 for k in range(8)]+[int(good),1]):
            self.events.append((now,b))
            now+=(425,443,428,440,431,437,434,426,442,433,436)[j]
    def inspect(self,t):
        assert t.state>>8 & ~1 == 0
        self.out.see(t.time,t.state)
        while self.events and self.events[0][0]<=t.time:
            at,self.rx=self.events.pop(0);assert at==t.time
        t.pins(253|(self.rx<<1))


class Sensor:
    def __init__(self,reply,clamp):
        self.bus=I2C(reply,clamp)
        self.out=UartCapture(2)
        self.events=self.bus.events
    def inspect(self,t):
        assert t.state>>8 & ~7 == 0
        self.out.see(t.time,t.state)
        class TwoBusPins:
            state=t.state&0x0303
            time=t.time
            pins=t.pins
        self.bus.inspect(TwoBusPins)


def run(library,trace,legacy=False):
    words,seg=link([(f,(ROOT/f'programs/{f}.ppe').read_text()) for f in ('uart_echo','sensor_uart')],isa='v6')
    t=Top(library,Passive(),half=5,trace=trace,host_type=CheckedHost);h=t.host
    try:
        h.load(words);print('LOAD',len(words),'words',hex(image_crc(words)),seg)
        def select(k,p,od):
            assert t.state>>8==0
            t.peer=p;p.inspect(t)
            h.select(seg[k]['first'],seg[k]['last'],od);return p
        for good in (True,False):
            p=select('uart_echo',Echo(),0);h.start(0x96);p.send(t,0x69,good)
            # The host leaves its pins alone. The target must reply autonomously.
            t.advance(10900)
            if good and not legacy:
                assert h.status()==DONE and h.page(0)==0x69;p.out.check(0x69,434,t.time)
            else:
                assert h.status()==FAULT and not p.out.transitions;h.park()
        for clamp in (False,True):
            p=select('sensor_uart',Sensor(0xb6,clamp),3);h.start(0x27)
            t.advance(12100)
            p.bus.check(0x27,0xb6)
            if not clamp and not legacy:
                assert h.status()==DONE and h.page(0)==0xb6
                beginning=p.out.check(0xb6,434,t.time)
                assert beginning>=p.bus.bus.stops[0]+65
            else:
                assert h.status()==FAULT and not p.out.transitions;h.park()
        assert t.state>>8==0 and h.page(2)==130
        print('PASS','V5 rejects selected new opcode' if legacy else 'V6 independently decoded autonomous replies',
              'good/bad UART, I2C register read with stretch and STOP clamp, cycles',t.time)
        return t.time
    finally:t.close()


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--library',type=Path,required=True);p.add_argument('--trace',type=Path)
    p.add_argument('--legacy',action='store_true')
    args=p.parse_args()
    if args.trace:args.trace.parent.mkdir(parents=True,exist_ok=True)
    run(args.library,args.trace,args.legacy)
