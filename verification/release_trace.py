"""Generate a public-pin transaction that ends while two output lanes are high."""
import argparse
from pathlib import Path
from tools.assembler import assemble
from tools.host import CheckedHost
from verification.top_sim import Top


class Passive:
    events=()
    def __init__(self): self.seen=False;self.released=False
    def inspect(self,d):
        state=d.state; enabled=state>>8
        if enabled:
            assert enabled==15 and (state&15)==5
            self.seen=True
        elif self.seen:
            self.released=True
        d.pins(255)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--library',required=True,type=Path)
    p.add_argument('--trace',required=True,type=Path)
    a=p.parse_args();a.trace.parent.mkdir(parents=True,exist_ok=True)
    peer=Passive();t=Top(a.library,peer,half=8,trace=a.trace,host_type=CheckedHost)
    try:
        t.host.load(assemble('DRIVE 15,5,15\nDELAY 100\nEND'));t.host.start()
        assert t.host.finish(300)==0 and peer.seen and peer.released
        t.advance(50)
        assert t.state>>8==0
        print('PASS released all four GPIOs, raw disconnected value',hex(t.state&255),'clocks',t.time)
    finally:t.close()


if __name__=='__main__':main()
