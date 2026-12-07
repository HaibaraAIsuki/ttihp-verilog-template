"""Single-drop pin-level DS18B20 Read ROM responder and independent timing checks."""
import argparse
from collections import Counter
import heapq
import math
from pathlib import Path
import random

from tools.onewire import read_rom_image, validate_ds18b20, crc8
from verification.engine_sim import Engine, check_terminal


def ref_crc(payload):
    # Independently apply the forward polynomial to bit-reversed wire bytes.
    reverse=lambda b: int(f"{b:08b}"[::-1],2)
    remainder=0
    for b in payload:
        remainder ^= reverse(b)
        for _ in range(8):
            remainder=((remainder<<1) ^ (0x31 if remainder&0x80 else 0)) & 0xff
    return reverse(remainder)


class Device:
    def __init__(self, rom, rng, presence=(1600,5600), behavior='ok', launch=None):
        self.rom=rom
        self.rng=rng
        self.presence=presence
        self.behavior=behavior
        self.launch=launch
        self.events=[]
        self.dq_low=behavior=='stuck_initial'
        self.master_low=False
        self.edge=0
        self.lows=[]
        self.falls=[]
        self.samples=[]
        self.releases=[]
        self.phase=0
        self.command=0
        self.stall_seen=False

    def queue(self,time,event):
        # Quantize independently generated peer instants onto the next external
        # update of this clock-stepped harness, one fractional phase per event.
        heapq.heappush(self.events,(math.ceil(time),event))

    def inspect(self,d):
        now=d.time
        state=d.state
        out, oe=state&255,state>>8&255
        assert not out & oe, "controller actively drove DQ high"
        assert oe & ~1 == 0, "unrelated lanes must not be driven"
        low=bool(oe&1)
        if low!=self.master_low:
            if low:
                self.edge+=1
                self.falls.append(now)
                if self.edge == 2:
                    assert now-self.releases[0] >= 24000,"reset recovery under 480 us"
                if self.edge >= 3:
                    assert now-self.releases[-1] >= 50,"recovery under 1 us"
                    # A paused byte boundary may add arbitrary released-high recovery.
                    duration=now-self.falls[-2]
                    assert duration>=3000, ("slot under 60 us",duration)
                    if (self.edge-10)%8==0 and self.edge>=18 and duration>6000:
                        self.stall_seen=True
                    else:
                        assert duration<=6000, ("unexpected slot delay",self.edge,duration)
                if 2<=self.edge<=9:
                    # The device samples at a varied point in its specified
                    # write window, independently of how long the master drove.
                    self.queue(now+self.rng.uniform(750,2999),'sample')
                elif self.edge>=10:
                    assert self.command==0x33, f"unexpected ROM command 0x{self.command:02x}"
                    bit_index=self.edge-10
                    assert bit_index<64
                    bit=(self.rom[bit_index//8]>>(bit_index%8))&1
                    if self.behavior=='stuck_mid' and bit_index==21:
                        self.queue(now+60,'stuck')
                    elif not bit:
                        onset=self.rng.uniform(20,690) if self.launch is None else self.launch
                        self.queue(now+onset,'low')
                        self.queue(now+self.rng.uniform(760,2950),'high')
            else:
                lasted=now-self.falls[-1]
                self.lows.append(lasted)
                self.releases.append(now)
                if self.edge==1 and self.behavior=='deadline':
                    # The host deliberately ABORTed before issuing a full reset.
                    assert 0 < lasted < 24000 and not self.events
                elif self.edge==1:
                    assert lasted>=24000, ("reset low under 480 us",lasted)
                    if self.behavior!='absent':
                        after,length=self.presence
                        self.queue(now+after,'low')
                        if self.behavior!='stuck_presence':
                            self.queue(now+after+length,'high')
                elif self.edge<=9:
                    assert 50<=lasted<=750 or 3000<=lasted<=6000, ("write low time",lasted)
                else:
                    assert 50<=lasted<750,("read-low length",lasted)
            self.master_low=low
        while self.events and self.events[0][0]<=now:
            when,event=heapq.heappop(self.events)
            assert when==now,(when,now)
            if event=='sample':
                bit=int(not (self.master_low or self.dq_low))
                self.command |= bit << (self.edge-2)
                self.samples.append(bit)
            elif event=='stuck': self.behavior='stuck';self.dq_low=True
            elif self.behavior!='stuck': self.dq_low=event=='low'
        d.pins(254 if self.dq_low else 255)


def one_read(d, rom, *, seed=0, presence=(1600,5600), behavior='ok', service=317,
             crc_good=True, expect_fault=False, launch=None, permit_mismatch=False, image=None):
    generator=random.Random(seed)
    peer=Device(rom,generator,presence,behavior,launch)
    d.load(read_rom_image() if image is None else image,1)
    d.pins(254 if behavior=='stuck_initial' else 255)
    d.step(8);d.start()
    start=d.time
    next_poll=start+service
    received=bytearray()
    while d.state>>24==1:
        assert d.time-start < 1000000 + 12*service
        peer.inspect(d)
        assert d.fifo & 0xc0 == 0
        if d.time>=next_poll:
            next_poll=d.time+service+generator.randrange(17)
            if d.fifo&1:
                received.append(d.fifo>>8)
                d.cmd(9)
                continue
        next_event=min(next_poll,peer.events[0][0] if peer.events else d.time+8000)
        assert next_event>d.time
        d.step(next_event-d.time,watch=True)
    peer.inspect(d)
    if expect_fault:
        check_terminal(d.state,fault=True)
        return peer, received
    while d.fifo&1:
        received.append(d.fifo>>8)
        d.cmd(9)
    assert len(received)==8,(len(received),peer.edge)
    check_terminal(d.state,received[-1])
    assert peer.edge==73 and peer.command==0x33
    assert peer.samples==[1,1,0,0,1,1,0,0]
    assert peer.lows[1:9] == [300,300,3150,3150]*2
    assert peer.lows[9:]==[100]*64
    if not permit_mismatch:
        assert received == bytes(rom), (received,rom)
        if crc_good: assert validate_ds18b20(received)==received
        else:
            try: validate_ds18b20(received)
            except ValueError as exc: assert 'CRC' in str(exc)
            else: raise AssertionError("host accepted corrupt ROM")
    return peer,received


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--library',type=Path,default=Path('runs/verification/v3/engine.so'))
    p.add_argument('--rounds',type=int,default=128)
    p.add_argument('--seed',type=int,default=0x1d5b20)
    args=p.parse_args()
    rng=random.Random(args.seed);counts=Counter()
    assert crc8(b"123456789")==ref_crc(b"123456789")==0xa1
    d=Engine(args.library)
    try:
        for i in range(args.rounds):
            payload=bytes([0x28])+rng.randbytes(6)
            checksum=ref_crc(payload)
            bad=i%5==0
            rom=payload+bytes([checksum^(1<<(i%8) if bad else 0)])
            # Include all combinations of presence endpoints. Other cases use
            # fractional peer instants through the allowed interval.
            if i<4: presence=((750,3000)[i&1],(3000,12000)[i>>1])
            else: presence=(rng.uniform(750,3000),rng.uniform(3000,12000))
            service=100000 if i%11==0 else rng.randrange(217,3100)
            peer,res=one_read(d,rom,seed=rng.getrandbits(32),presence=presence,
                               service=service,crc_good=not bad)
            if service==100000:
                assert peer.stall_seen
                counts['long_host_service']+=1
            counts['crc_rejected' if bad else 'valid_rom']+=1
        fixed=bytes([0x28,0xaa,0x55,0x33,0xcc,0x01,0x80])
        rom=fixed+bytes([ref_crc(fixed)])
        for behavior in ('absent','stuck_initial','stuck_presence','stuck_mid'):
            one_read(d,rom,behavior=behavior,expect_fault=True)
            counts[behavior]+=1
        for probe in (710,715,719,720,721,722,723,724):
            peer,response=one_read(d,rom,launch=probe,permit_mismatch=True)
            if response==rom: counts['late_read_still_valid']+=1
            else: counts['too_late_observed_wrong']+=1
            print('zero_response_start_clock',probe,'correct',response==rom)
        assert counts['too_late_observed_wrong'] and counts['late_read_still_valid']
        assert peer.lows[0]>=24000
        print('reset_low_ticks',peer.lows[0],'reset_high_ticks',peer.falls[1]-peer.releases[0],
              'write_one_ticks',peer.lows[1], 'write_zero_ticks',peer.lows[3],
              'read_low_ticks',peer.lows[9],'read_slot_ticks',peer.falls[10]-peer.falls[9])
    finally: d.close()
    print('PASS seed',args.seed,'random_roms',args.rounds)
    for k,n in counts.items():print(k,n)


if __name__=='__main__':main()
