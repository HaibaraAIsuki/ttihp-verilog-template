# SPDX-License-Identifier: Apache-2.0
"""Decode a replay independently of the Verilog peer counters and expected values."""
from bisect import bisect_right
import hashlib
import runpy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
execute = runpy.run_path(str(ROOT/'verification/service/run.py'))['run']
OBSERVER = '''module observe;
 always @(posedge quad.clk)
   $display("PIN %0d %03h %02h %01h",quad.tick,quad.pins,quad.oe,quad.dout[7:4]);
endmodule
'''


def decode(path,cfg,packet,early):
    (path/'observe.v').write_text(OBSERVER)
    execute(path,'pin-build.log','iverilog','-g2012','-DPPE_PORTABLE_RAM','-s','quad',
            '-s','observe','ppe_sample_filter.v','sim_engine.v','router.v','mac.v','stream.v',
            'replay.sv','observe.v','-o','pins.vvp')
    execute(path,'pins.log','vvp','-N','pins.vvp')
    samples=[]
    for s in (path/'pins.log').read_text().splitlines():
        if s.startswith('PIN '):
            _,tick,pins,oe,data=s.split()
            assert int(tick)==cfg['initial_tick']+len(samples)
            samples.append(tuple(int(v,16) for v in [pins,oe,data]))
    assert len(samples)==356
    rom=[int(v,16) for v in (path/'reply.hex').read_text().split()]
    assert len(rom)==128
    results=[]
    stream=bytes(b for pins,oe,d in samples for b in (pins>>8,pins&255,oe,d))
    for i in range(4):
        word=(packet>>(38*i))&0xffffffff
        n=(packet>>(38*i+32))&63
        edge=(packet>>(152+32*i))&0xffffffff
        extra=edge
        if cfg.get('mixed'):
            extra=(packet>>(280+32*i))&0xffffffff
            edge &= extra
        active=n<=32
        length=n if active else 0
        slots=[16]
        for j in range(32):
            period=9+((extra>>j)&1) if cfg.get('variable') else 10
            slots.append(slots[-1]+period)
        high_cs=slots[length]+7
        suffix=[0]*length
        line=[]
        for t,(pins,oe,data) in enumerate(samples):
            # Each bit occupies positions 1..10 in the serial slot. MOSI
            # already presents bit 31 during the sixteen-clock lead.
            select=active and 1<=t<high_cs
            bit=bisect_right(slots,t-1)-1
            phase=t-slots[bit]-1 if 0<=bit<32 else -1
            mosi=0
            if select and max(bit,0)<length:
                mosi=(word>>(31-max(bit,0)))&1
            high=0
            if 0<=bit<length:
                high=int(phase>=5+((edge>>bit)&1))
                suffix[bit]+=high
            assert (pins>>(3*i))&7==(int(not select)+2*high+4*mosi)
            assert oe&15==0
            driven=(oe>>(4+i))&1
            val=(data>>i)&1
            if line and line[-1][0] and not driven:
                assert val==line[-1][1]
            if t>=high_cs+4:
                assert not driven
            line.append((driven,val))
        assert all(count==slots[j+1]-slots[j]-5-((edge>>j)&1) for j,count in enumerate(suffix))
        if word>>24==5 and length>=8:
            start,value=8,(2 if i in (1,2) else 0)
        elif word>>15==0x600 and length>=24:
            start,value=24,rom[(word>>8)&127]
        else:
            start,value=None,None
        count=0
        if start is None:
            assert not any(pair[0] for pair in line)
        else:
            for t,(driven,_) in enumerate(line):
                if driven:
                    assert slots[start]<t<slots[start+8]+6
            count=min(8,length-start)
            for j in range(count):
                pos=start+j
                origin=slots[pos]
                expected=(1,(value>>(7-j))&1)
                low=5+((edge>>pos)&1)
                for sample in range(origin+5,origin+low+2):
                    assert line[sample]==expected
        if early and i==2:
            assert start==24 and count and not (edge>>24)&1
            # Inspect the physical observation, separately from the sticky failure.
            index=slots[24]+4
            assert line[index]!=(1,value>>7) and line[index+1]==(1,value>>7)
        low6=(edge&((1<<length)-1)).bit_count()
        obs=dict(length=n,low5=length-low6,low6=low6,response=count)
        if cfg.get('mixed'):
            slots10=(extra&((1<<length)-1)).bit_count()
            obs.update(low5_high5=slots10-low6,low5_high4=length-slots10)
        results.append(obs)
    return dict(pins_sha256=hashlib.sha256(stream).hexdigest(),lanes=results)
