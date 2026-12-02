"""Reference traces for the 256-word synchronous SRAM and resident programs."""
import argparse
from pathlib import Path
from engine_vectors import Stimulus
from binascii import crc_hqx


def bank(stim, words, lo, hi, start=True):
    stim.load(words, start=False)
    stim.tick(10, lo | hi << 8)
    if start:
        stim.tick(5, len(words))


def resident(stim, trials):
    r, m = stim.random, stim.model
    stim.tick(rst_n=0)
    stim.tick(rst_n=0)
    # Load every bit position and launch at every address, including word 255.
    # A successful END latches the sampled cycle trace. A second image has
    # interleaved DELAY, jumps and END words to expose a one-slot fetch skew.
    image = [0] * 256
    stim.load(image, start=False)
    for base in range(256):
        stim.tick(10, base * 257)
        stim.tick(5, 256)
        stim.run(1)
        assert m.state == "done"
    for target in [0, 1, 63, 64, 127, 128, 254, 255]:
        base, hi = 1, 254
        image = [0x2000 | r.randrange(4096) for _ in range(256)]
        image[base] = 0x9000 | target
        image[target] = 0 if target != base else image[base]
        bank(stim,image,base,hi)
        stim.run(3)
        assert m.state == ("fault" if target in (0,255) else "running" if target == base else "done")
    stim.load([0] * 256,start=False)
    stim.tick(2,0xdeaf)
    assert m.state == "fault" and len(m.image) == 256
    for lo,hi in [(0,0),(0,1),(1,0),(1,1),(1,2),(0,255)]:
        bank(stim,[0,0],lo,hi)
        stim.run(3)
        assert m.state == ("done" if lo<=hi<2 else "fault")
    for op in [0x9000, 0xb000, 0x7000, 0xd000, 0xd200]:
        for target in [62,63,64,65,126,127,128,129]:
            lo,hi=64,128
            words=[0]*192
            words[lo]=0x6002
            words[lo+1]=op|target
            words[lo+2]=0
            words[126]=0xc000 if op==0xb000 else 0
            bank(stim,words,lo,hi)
            stim.run(16,pins=0)
            if not lo<=target<=hi:
                assert m.state == "fault"
    if m.revision == 5:
        # Failed transactions must release GPIO, preserve acknowledged RX bytes
        # in order, allow hot recovery and keep a resident image across PARK.
        bank(stim, [0x4000,0xf800,0x4000,0xf800,0xe000,0x2fff,0xe001,0x9006],
             0,4)
        stim.run(8,pins=1)
        assert m.state=="fault" and len(m.rxq)==2
        stim.tick(9); stim.tick(9)
        assert m.state=="fault" and not m.rxq
        stim.tick(11)
        assert m.state=="idle" and len(m.image)==8
        stim.tick(10,5|(7<<8)); stim.tick(3,0); stim.tick(5,8)
        stim.tick(0)
        assert m.out==15 and m.state=="running"
        # REQUEST arrives exactly at CHECKPOINT.
        stim.tick(12)
        assert m.state=="done" and not m.out and not m.stop_requested
        stim.tick(5,8); stim.tick(12)
        assert m.stop_requested
        stim.tick(0)
        assert m.state=="done"
        # Infinite TXGET has no safe point, so only PARK guarantees release.
        bank(stim,[0x2f5f,0xf7ff,0xe001,0],0,3)
        stim.run(8); stim.tick(12); stim.run(32)
        assert m.state=="running" and m.stop_requested
        stim.tick(11)
        assert m.state=="idle" and not m.rxq and not m.txq
        stim.tick(8,0x67); stim.tick(5,4); stim.run(4)
        assert m.state=="done"
    for _ in range(trials):
        depth=r.randint(8,256)
        base=r.randrange(depth-7)
        size=r.randint(7,min(32,depth-base))
        hi=base+size-1
        words=[r.randrange(65536) for _ in range(depth)]
        # Random windows contain executable loops/calls, with a known return
        # site and rich data anywhere outside. Every address is absolute.
        sub=hi-1
        words[base:base+5]=[0x6000+r.randint(1,4),0xb000+sub,0x7000+base+1,0xe001 if m.revision>=5 else 0x1000,0]
        words[sub]=r.choice([0x2000+r.randrange(4096),0x4000+r.randrange(8),
                             0x5000+r.randrange(8),0x1000+r.randrange(9),0xa000+r.randrange(256)])
        words[hi]=0xc000
        bank(stim,words,base,hi)
        for _ in range(64):
            if m.state!="running": break
            if m.revision>=5 and r.randrange(16)==0:
                stim.tick(12)
            else:
                stim.tick(7)
        assert m.state=="done"
        if m.revision>=5:
            stim.tick(8,r.randrange(256))
            old=m.image[:]
            stim.tick(11)
            assert m.image==old and not m.txq
        # Restart the resident window and interrupt it at a random edge.
        stim.tick(5,depth); stim.run(r.randrange(8)); stim.tick(6)
        assert m.state=="fault"
    stim.tick(1)


def integrity(s,all_bits):
    r,m=s.random,s.model
    words=[r.randrange(65536) for _ in range(256)]
    # Compare every one-bit corruption of one fully occupied image against
    # the independent, bytewise standard-library checksum. Each attempt is
    # presented to the actual RTL over its engine command interface.
    expected=crc_hqx(b"".join(w.to_bytes(2,"big") for w in words),65535)
    positions=range(4096) if all_bits else list(range(16))+[127,128,511,1024,2048,4095]
    for position in positions:
        s.tick(1)
        for i,w in enumerate(words):
            s.tick(2, w^(1 << (position%16)) if i == position//16 else w)
        s.tick(13,expected)
        assert m.state=="fault" and not m.image and not m.sealed
        s.tick(11)
        s.tick(5,256)
        assert m.state=="fault"
    bank(s,[0xb002,0,0],0,2)
    s.run(3)
    assert m.state=="done"
    s.tick(13,0); s.tick(11); s.tick(5,3)
    assert m.state=="fault"
    s.load([0,0xa505,0xe001],start=False)
    checksum=crc_hqx(bytes.fromhex("0000a505e001"),65535)
    s.tick(13,checksum)
    assert m.sealed
    s.tick(11); s.tick(10,0x0200)
    assert m.sealed
    s.tick(5,3); s.run(1); s.tick(12)
    assert m.state=="done" and m.sealed
    s.tick(2,0)
    assert m.state=="fault" and m.sealed
    s.tick(1)
    assert not m.sealed
    # For each mask, vary the phase and width of pulses around the 4-sample
    # threshold, then repeat with random pulses while the engine samples.
    for mask in range(16):
        for pulse in range(1,7):
            words=[0x2f0f]+[0x4000+((i//8)&3) for i in range(32)]+[0]
            s.load(words,od=mask<<4,start=False); s.tick(5,len(words),pins=0)
            for i in range(34):
                s.tick(7,pins=(0xf if (i%(pulse+2))<pulse else 0))
            assert m.state=="done"
    s.tick(1)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("output",type=Path)
    p.add_argument("--revision",choices=("4a","4b","4c","4d","5","6"),required=True)
    p.add_argument("--seed",type=int,default=1203)
    p.add_argument("--trials",type=int,default=500)
    p.add_argument("--all-bits",action="store_true")
    args=p.parse_args()
    with args.output.open("w") as f:
        s=Stimulus(f,args.seed,{"4a":4,"4b":5,"4c":6,"4d":7,"5":7,"6":8}[args.revision])
        resident(s,args.trials)
        s.random_programs(args.trials)
        s.streaming(args.trials)
        if args.revision in ("4c","4d","5","6"): integrity(s,args.all_bits)
        if args.revision=="6":
            from forward_vectors import forwarding
            forwarding(s)
        print(f"v{args.revision} seed={args.seed} trials={args.trials} edges={s.edges}")


if __name__ == "__main__":
    main()
