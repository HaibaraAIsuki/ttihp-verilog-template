#!/usr/bin/env python3
"""Return an already known test fixture to a verified inactive condition."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import time
from link import LabLink


def park(link):
    link.ir(2)
    assert link.words([0x80000000,0])[1]==0x50504532
    link.words([0x10000000,0x70000000])
    st=link.words([0x80000001,0])[1]
    flags=link.words([0x80000002,0])[1]
    # Direct USER2 capture returns all four DUT driver enables in bits 7:4.
    link.ir(3); link.tms(3,1); samples=link.exchange(bytes(16))
    link.exit_scan();link.ir(2)
    assert st==0xc5a1a000 and flags==0,(hex(st),hex(flags))
    assert all(v==0x0f for v in samples[2:]),samples.hex()
    return dict(status_result=hex(st),fixture_flags=hex(flags),pin_capture=samples.hex(),
                output_enables=0,pins=15,utc=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()))


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path)
    args=p.parse_args()
    with closing(LabLink()) as link: result=park(link)
    dump=json.dumps(result,indent=2)+'\n'
    if args.out: args.out.write_text(dump)
    print(dump)
if __name__=='__main__':main()
