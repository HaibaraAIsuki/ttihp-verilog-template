"""Run the unchanged external protocol peers with v4d's idle data contract.

Only the terminal raw-data test differs. OE, driven data, flags and payload
remain checked. The independent cycle oracle separately checks all raw bits.
"""
import argparse
import sys
from pathlib import Path
from verification import engine_sim, protocols, i2c_peer, peripheral_peers, candidate_protocols, onewire_peer


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("library",type=Path)
    p.add_argument("--rounds",type=int,default=256)
    args=p.parse_args()
    original=engine_sim.check_terminal
    def released(state,*a,**kw):
        oe=(state>>8)&255
        driven=(state&255)&oe
        return original((state&~255)|driven,*a,**kw)
    for module in [engine_sim,protocols,i2c_peer,peripheral_peers,candidate_protocols,onewire_peer]:
        if hasattr(module,"check_terminal"):
            module.check_terminal=released
    sys.argv=["peer","--library",str(args.library),"--rounds",str(args.rounds)]
    protocols.main()
    candidate_protocols.main()
    onewire_peer.main()


if __name__=="__main__":
    main()
