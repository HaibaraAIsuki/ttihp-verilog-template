"""Generate tested serial host transactions and compact, per-cycle pin vectors."""
import argparse
from pathlib import Path
import random
from tools.host import Host,CheckedHost
from tools.jtag_idcode import read_idcode
from tools.onewire import read_rom
from verification.top_sim import Top
from verification.onewire_peer import Device,ref_crc
from verification.jtag_idcode import IdTarget


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--library',required=True,type=Path)
    p.add_argument('--out',required=True,type=Path)
    p.add_argument('--checked',action='store_true',help='seal each image on revision 4c')
    args=p.parse_args();out=args.out;out.mkdir(parents=True,exist_ok=True)
    host=CheckedHost if args.checked else Host
    pre=bytes.fromhex('28aa5533cc0180');rom=pre+bytes([ref_crc(pre)])
    for label,peer in [('onewire',Device(rom,random.Random(0x18b20))),
                       ('idcode',IdTarget(0x41234093,'pause_ir',lag=9))]:
        f=out/(label+'.trace')
        t=Top(args.library,peer,half=12,trace=f,host_type=host)
        try:
            if label=='onewire':
                assert read_rom(t.host,120000)==rom
                assert peer.edge==73 and peer.command==0x33
            else:
                assert read_idcode(t.host,10000)==0x41234093
                peer.check()
            print(label,'independent peer and host PASS','cycles',t.time)
        finally: t.close()
        print(label,'RLE lines',len(f.read_text().splitlines()))


if __name__=='__main__':main()
