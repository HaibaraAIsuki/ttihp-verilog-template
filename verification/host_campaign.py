"""Run the portable host library against the public bus of the selected RTL revision."""
import argparse
import binascii
import ctypes as C
from pathlib import Path
import random

from tools.host import CheckedHost, IDLE, DONE, RUNNING, FAULT, image_crc
from tools.resident import link
from tools.assembler import assemble


class Lab:
    def __init__(self,path):
        self.api=C.CDLL(str(path.resolve()))
        ptr=C.c_void_p
        self.api.lab_new.argtypes=[]; self.api.lab_new.restype=ptr
        self.obj=self.api.lab_new()
        for name, result, args in [
            ("read",C.c_uint8,[]),("oe",C.c_uint8,[]),("cycle",C.c_uint64,[]),
            ("ticks",None,[C.c_int]),("errors",C.c_int,[]),("write",None,[C.c_uint8]),
            ("control",None,[C.c_uint8,C.c_uint8]),("peer",None,[C.c_uint8,C.c_uint8]),("drop",None,[])]:
            f=getattr(self.api,"lab_"+name); f.argtypes=[ptr,*args]; f.restype=result
            setattr(self,name,lambda *a, f=f:f(self.obj,*a))
        self.host=CheckedHost(self.write,self.read,lambda:self.ticks(4))


def checked_campaign(lab, rounds, seed):
    h=lab.host
    rng=random.Random(seed)
    for r in range(rounds):
        reserved=1 + rng.randrange(205)  # force addresses throughout SRAM
        sources=[
            ("unrunnable_padding","FAIL\n"*reserved),
            ("pattern","COUNT 2\nagain: CALL symbol\nLOOP again\nEND\nsymbol: DRIVE 15,5,15\nDELAY 24\nRET"),
            ("sample","COUNT 8\nbit: SAMPLE 1,LSB\nLOOP bit\nEND"),
            ("long","DRIVE 1,1,1\nDELAY 305\nCHECKPOINT\nJUMP 0"),
            ("block","TXGET FOREVER\nEND")]
        image, spans=link(sources)
        crc=binascii.crc_hqx(b"".join(w.to_bytes(2,"big") for w in image),0xffff)
        assert image_crc(image)==crc
        h.load(image)
        assert h.page(2)==130
        for who in ("pattern","sample","long","block"):
            area=spans[who]
            h.select(area["first"],area["last"])
            assert h.page(2)==130 and lab.oe()==0
            if who=="sample":
                val=bool(rng.getrandbits(1))
                lab.peer(2,2 if val else 0)
                h.start(); assert h.finish(128)==(255 if val else 0)
                lab.peer(0,0)
            elif who=="pattern":
                h.start()
                assert lab.oe()==15
                assert h.finish(64)==0 and lab.oe()==0
            elif who=="long":
                h.start()
                assert h.status()==RUNNING and lab.oe()==1
                h.request_stop()
                assert h.finish(128)==0 and lab.oe()==0
                # Repeating STOP after natural completion leaves DONE alone.
                h._send(12); assert h.status()==DONE
            elif who=="block":
                h.start(); h.request_stop()
                assert h.status()==RUNNING and h.page(2)&64
                h.park(); assert h.status()==IDLE and lab.oe()==0 and h.page(2)==130
        # A single corrupted bit should reject this download even though word
        # count and all wire frame lengths still match.
        pos=rng.randrange(len(image))
        broken=image.copy(); broken[pos] ^= 1<<rng.randrange(16)
        h.load(broken,seal=False); h._send(13,crc)
        assert h.status()==FAULT and lab.oe()==0
        h.park(); h._send(5,len(image))
        assert h.status()==FAULT
        assert not lab.errors()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--library",type=Path,required=True)
    p.add_argument("--rounds",type=int,default=16)
    p.add_argument("--seed",type=int,default=0x4d04)
    a=p.parse_args()
    lab=Lab(a.library)
    try:
        checked_campaign(lab,a.rounds,a.seed)
        print(f"PASS {a.rounds} complete load/switch/corruption campaigns seed={a.seed}; {lab.cycle()} active clock cycles")
    finally: lab.drop()


if __name__=="__main__":
    main()
