# SPDX-License-Identifier: Apache-2.0
"""Compare the standalone C99 host with the active RTL over its public pins."""
import argparse
import binascii
import ctypes as c
import hashlib
import json
from pathlib import Path
import random

from tools.host import frame_levels, image_crc
from tools.resident import link
from verification.host_campaign import Lab

OK, RANGE, BUSY, FAULT, TIMEOUT, EMPTY, FULL, NO_DEVICE = range(8)
OUT = c.CFUNCTYPE(None, c.c_void_p, c.c_uint8)
IN = c.CFUNCTYPE(c.c_uint8, c.c_void_p)
WAIT = c.CFUNCTYPE(None, c.c_void_p)


class Host(c.Structure):
    _fields_ = [('board', c.c_void_p), ('write_ui', OUT), ('read_uo', IN),
                ('wait_half', WAIT), ('length', c.c_uint16)]


class Transport:
    """Scoreboard the C-generated frames using only raw CS/SCLK/data wires."""
    def __init__(self, lab, rng):
        self.lab, self.rng = lab, rng
        self.levels, self.frames, self.errors = [], [], []
        self.prev, self.flips, self.bit_to_scramble = 9, 0, None
        self.stuck_status = False
        self.min_wait, self.max_wait = 1000, 0
        self.callbacks = [OUT(self.write), IN(self.read), WAIT(self.wait)]

    def read(self, _):
        return 0xff if self.stuck_status else self.lab.read()

    def wait(self, _):
        # Independent variable dwell for EVERY host half-frame, no phase lock
        # to any transaction or async peer. Exact ticks (no analog noise).
        ticks = self.rng.choice([4, 4, 5, 6, 7, 8, 13, 17])
        self.min_wait = min(self.min_wait, ticks)
        self.max_wait = max(self.max_wait, ticks)
        self.lab.ticks(ticks)

    def write(self, _, value):
        if self.prev & 1 and not value & 1:
            self.levels = [9]  # the preceding CS-high idle can additionally select a read page
        actual = value
        if not value & 1:
            self.levels.append(value)
            # Set up both the low (data setup) and high half for bit n. This
            # models a wrong transmitted bit even with ample setup and hold.
            i = len(self.levels) - 1
            if (self.bit_to_scramble is not None and len(self.frames) == self.bit_to_scramble[0]
                    and i in (2+2*self.bit_to_scramble[1], 3+2*self.bit_to_scramble[1])):
                actual ^= 4
                self.flips += 1
        elif not self.prev & 1:
            self.levels.append(value)
            bits = [(v >> 2) & 1 for v in self.levels if v & 2 and not v & 1]
            word = sum(b << i for i,b in enumerate(reversed(bits)))
            op, arg = word >> 16, word & 0xffff
            if len(bits) != 24 or op > 15 or self.levels != list(frame_levels(op, arg)):
                self.errors.append([len(self.frames),word,self.levels.copy()])
            self.frames.append((op, arg))
        self.prev = value
        self.lab.write(actual)


def setup_api(file):
    lib=c.CDLL(str(file.resolve()))
    h=c.POINTER(Host)
    types={
        'init':[h,c.c_void_p,OUT,IN,WAIT],
        'load':[h,c.POINTER(c.c_uint16),c.c_size_t],
        'select':[h,c.c_uint,c.c_uint,c.c_uint,c.c_uint],
        'start':[h,c.c_uint8], 'push':[h,c.c_uint8],
        'pop':[h,c.POINTER(c.c_uint8)],'finish':[h,c.c_uint,c.POINTER(c.c_uint8)],
        'park':[h],'request_stop':[h]}
    for name,args in types.items():
        fun=getattr(lib,'ppe1_'+name);fun.argtypes=args;fun.restype=c.c_int
    lib.ppe1_crc16.argtypes=[c.POINTER(c.c_uint16),c.c_size_t]
    lib.ppe1_crc16.restype=c.c_uint16
    return lib


def campaign(lab_file, host_file, rounds, seed):
    rng=random.Random(seed)
    lib=setup_api(host_file); lab=Lab(lab_file); wire=Transport(lab,rng)
    host=Host(); h=c.byref(host); buf=c.c_uint8(); out=c.byref(buf)
    try:
        wire.stuck_status=True
        assert lib.ppe1_init(h,None,*wire.callbacks)==NO_DEVICE
        wire.stuck_status=False
        assert lib.ppe1_init(h,None,*wire.callbacks)==OK
        assert lib.ppe1_load(h,None,1)==RANGE and lib.ppe1_start(h,0)==RANGE
        assert lib.ppe1_crc16(None,0)==0xffff
        cases={}
        for n in range(rounds):
            # Randomized placement in data and address space, ending exactly at
            # the last SRAM word often enough to exercise 8/9-bit boundaries.
            body=[('echo','COUNT 8\ns: SAMPLE 0,MSB\nLOOP s\nRXPUT 1\nEND'),
                  ('stop','DRIVE 2,2,2\nx: DELAY 191\nCHECKPOINT\nJUMP x'),
                  ('forever','DRIVE 2,2,2\nTXGET FOREVER\nEND'),
                  ('fault','RXPUT 8\nFAIL')]
            rng.shuffle(body)
            total0=len(link(body)[0])
            length=256 if n%4==0 else rng.randint(total0+1,255)
            body.insert(rng.randrange(len(body)+1),('pad','FAIL\n'*(length-total0)))
            words,segs=link(body)
            arr=(c.c_uint16*len(words))(*words)
            crc=binascii.crc_hqx(b''.join(w.to_bytes(2,'big') for w in words),0xffff)
            assert image_crc(words)==lib.ppe1_crc16(arr,len(words))==crc
            assert lib.ppe1_load(h,arr,len(words))==OK and host.length==length
            assert lib.ppe1_select(h,0,length,0,0)==RANGE
            assert lib.ppe1_select(h,0,0,16,0)==RANGE
            def select(name):
                seg=segs[name]
                assert lib.ppe1_select(h,seg['first'],seg['last'],0,0)==OK
                assert lab.oe()==0
            select('echo')
            pin=rng.randrange(2);lab.peer(1,pin)
            assert lib.ppe1_start(h,rng.randrange(256))==OK
            assert lib.ppe1_finish(h,80,out)==OK and buf.value==255*pin
            assert lib.ppe1_pop(h,out)==OK and buf.value==255*pin
            assert lib.ppe1_pop(h,out)==EMPTY
            lab.peer(0,0)
            select('stop')
            assert lib.ppe1_start(h,0)==OK and lab.oe()==2
            assert lib.ppe1_select(h,0,0,0,0)==BUSY
            assert lib.ppe1_request_stop(h)==OK and lib.ppe1_finish(h,150,out)==OK
            assert lab.oe()==0
            select('forever')
            assert lib.ppe1_start(h,0)==OK
            assert lib.ppe1_finish(h,1,out)==TIMEOUT and lab.oe()==0 and host.length==length
            assert lib.ppe1_push(h,0)==OK and lib.ppe1_push(h,255)==OK
            assert lib.ppe1_push(h,7)==FULL
            select('fault')
            assert lib.ppe1_start(h,0) in (FAULT,OK)
            assert lib.ppe1_finish(h,8,out)==FAULT
            assert lib.ppe1_pop(h,out)==OK and buf.value==0 and lib.ppe1_pop(h,out)==FAULT
            assert lib.ppe1_park(h)==OK
            # Cover accidental payload corruption after the 24-bit serial header.
            idx=rng.randrange(len(words)); bit=8+rng.randrange(16)
            wire.bit_to_scramble=(len(wire.frames)+1+idx,bit)
            assert lib.ppe1_load(h,arr,len(words))==FAULT and host.length==0
            wire.bit_to_scramble=None
            assert lab.oe()==0 and lib.ppe1_park(h)==OK
            assert lib.ppe1_load(h,arr,len(words))==OK
            if n%2: lab.control(0,1)
            else: lab.control(1,0)
            lab.ticks(8);lab.control(1,1);lab.ticks(8)
            assert lib.ppe1_start(h,255)==FAULT and host.length==0 and lab.oe()==0
            assert not wire.errors and not lab.errors()
            cases[str(n)]={'length':length,'corrupted_word':idx,'msb_index':bit}
        assert wire.flips==2*rounds
        return {'status':'pass','seed':seed,'rounds':rounds,'system_clocks':lab.cycle(),
                'decoded_24_bit_host_frames':len(wire.frames),'wait_ticks':[wire.min_wait,wire.max_wait],
                'framing_errors':len(wire.errors),'bus_conflicts':lab.errors(),'cases':cases,
                'c_driver_sha256':hashlib.sha256(Path('tools/c/ppe1.c').read_bytes()).hexdigest()}
    finally: lab.drop()


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--rtl',type=Path,required=True)
    p.add_argument('--driver',type=Path,required=True)
    p.add_argument('--rounds',type=int,default=12);p.add_argument('--seed',type=int,default=15303)
    p.add_argument('--json',type=Path)
    a=p.parse_args();result=campaign(a.rtl,a.driver,a.rounds,a.seed)
    if a.json: a.json.write_text(json.dumps(result,indent=2)+'\n')
    print({k:v for k,v in result.items() if k!='cases'})
