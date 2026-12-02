#!/usr/bin/env python3
"""Read only two documented I²C PCB nets. Reject any synthesized output pad."""
import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import time
from link import Board,LabLink


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--bit',type=Path,required=True); p.add_argument('--out',type=Path,required=True)
    p.add_argument('--already-loaded',action='store_true')
    p.add_argument('--seconds',type=float,default=20)
    a=p.parse_args(); net=a.bit.with_name('board.json'); top=json.loads(net.read_text())['modules']['board']
    pins={}
    for name in ('clk','pcb_scl','pcb_sda'):
        port=top['ports'][name]
        paths=[v['type'] for v in top['cells'].values()
               if any(set(port['bits']).intersection(w) for w in v['connections'].values())]
        assert port['direction']=='input' and paths==['IBUF'],(name,paths)
        pins[name]=paths
    assert all(p['direction']=='input' for p in top['ports'].values())
    assert not any(c['type'] in ('OBUF','OBUFT','IOBUF','PULLUP','PULLDOWN','KEEPER') for c in top['cells'].values())
    with closing(LabLink()) as link:
        if not a.already_loaded: link.configure(a.bit)
        link.ir(2); b=Board(link)
        b.words([0x70000000,0xd0000000]); start=time.monotonic(); snaps=[]
        for k in range(max(1,round(a.seconds*10))):
            time.sleep(.1)
            clocks,lo1,lo2,edges=[b.page(v) for v in (8,9,10,11)]
            snaps.append(dict(seconds=time.monotonic()-start,clocks=clocks,scl_low=lo1,sda_low=lo2,
                              scl_transitions=edges>>16,sda_transitions=edges&65535))
        b.words([0x10000000,0x70000000])
        report=dict(bit_sha256=hashlib.sha256(a.bit.read_bytes()).hexdigest(),pin_cells=pins,
                    start_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime(time.time()-a.seconds)),
                    samples=snaps,final_status=b.status())
        a.out.write_text(json.dumps(report,indent=2)+'\n')
        print(json.dumps(report,indent=2))
if __name__=='__main__': main()
