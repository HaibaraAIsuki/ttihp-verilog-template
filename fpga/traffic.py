"""Live serial host queue service while a different oscillator exchanges UART frames."""
from extra import run_logged,calibrate
import async_link
from peers import bits
import time


def sink_bytes(b):
    cnt=b.page(13)&255
    assert cnt<=128
    vals=b.words([w for i in range(cnt) for w in (0xab000000|i,0x8000000f)]+[0])[2::2]
    assert all(v>>24==0xca for v in vals)
    return [v&255 for v in vals]


def suite(c,num):
    from experiments.v3 import firmware as fw
    b=c.b;rng=c.rng
    # Calibrate independent USB TCK per current run. The hardware host
    # measures traffic through UO and drives CS/SCLK/MOSI, not internal queues.
    clocks={d:calibrate(c,d) for d in (0,1,3,9)}
    for idx in range(18+num):
      baud=(115200,400000,1000000)[idx%3];per=round(50e6/baud)
      div={115200:9,400000:1,1000000:0}[baud];sym=clocks[div]
      scenario=('nominal','nominal','nominal','slowhost','bad_stop','false_start')[idx//3%6]
      n=48 if idx<18 else [16,32,48,96,128][(idx-18)%5]
      # MPSSE single-buffer span at this symbol width and rate.
      n=min(n,int(2850*sym/(per*10)))
      if scenario=='false_start' and baud==1000000:scenario='valid_ff_prefix';n=min(n,127)
      vals=[(i*149+idx*31)&255 for i in range(n)]
      gap=(per*12 if scenario=='slowhost' else (0 if idx%2 else per))
      def run(info):
        img=fw.assemble(fw.uart_rx(per));b.load(img);b.peer([],init=(0,0,15))
        b.words([0x50000418,0xa0000004,0xa9000000|1<<22|gap]);b.begin(0)
        if n>48:b.words([0xb0000000]) # full packet log in host RAM, bounded edge buffer
        ratio=per/sym;levels=[]
        for i,v in enumerate(vals):
            levels += [0]+bits(v,8,False)+[int(not (scenario=='bad_stop' and i==n//2))]
        symbols=[0,2,2]+[0x22]*16
        if scenario=='valid_ff_prefix':symbols += [0x20]*2+[0x22]*int(ratio*12)
        if scenario=='false_start':
            symbols += [0x20]*max(1,int(ratio*.2))+[0x22]*int(ratio*2)
        for i,v in enumerate(levels):symbols += [0x20|v<<1]*(round(ratio*(i+1))-round(ratio*i))
        symbols += [0x22]*12+[2]*3
        ret=async_link.send(b.link,symbols,div)
        # Once all input edges have passed, even a deliberately slow service
        # policy must drain bytes accepted before a fault.
        timed=time.monotonic()+.15
        while time.monotonic()<timed:
            h13=b.page(13);h14=b.page(14);q=b.page(7)
            if not q>>8&1 and not h14&0x80:break
        v=sink_bytes(b);st=b.status()[0];h15=b.page(15)
        b.words([0xa9000000,0xa0000000,b.frame(11)])
        s,r,f,rows=b.finish()
        info.update(direction='receive',baud=baud,scenario=scenario,words=img,source=vals,received=v,
                    host_gap_clocks=gap,host_half_sclk_clocks=4,adapter_symbol_clocks=sym,
                    runtime_status=st,registers=[h13,h14,h15],max_fifo_count=h14>>12&3,
                    last_pop_interval=h15>>8&65535,flags=f,trace=[[z.t,z.raw] for z in rows])
        assert h13>>24==0xc9 and h14>>24==0xcb and not h14&(1<<8)
        reference=([255] if scenario=='valid_ff_prefix' else [])+vals
        assert s==0xa0 and v==reference[:len(v)],(baud,scenario,len(v),len(vals),v[:12],vals[:12])
        if scenario=='slowhost':assert st==0xa4 and 1<len(v)<len(vals) and h14&(1<<9),(st,len(v),h14)
        elif scenario=='bad_stop':assert st==0xa4 and len(v)==n//2,(st,len(v),n)
        else:assert st==0xa1 and v==reference,(st,len(v),len(reference))
      run_logged(c,f'traffic/rx/{baud}/{scenario}/{n}/{idx}',run)
    for idx in range(12+num):
      baud=(115200,400000,1000000)[idx%3];per=round(50e6/baud)
      div={115200:9,400000:1,1000000:0}[baud];sym=clocks[div]
      n=16+(idx%3)*4; vals=[rng.randrange(256) for _ in range(n)]
      gap=0 if idx%2==0 else per*13;slow=gap>per*10
      def tx(info):
        img=fw.assemble('arm:\nBRPIN 1,1,arm\n'+fw.uart_tx(per));b.load(img);b.peer([],init=(0,0,15))
        b.words([0x50000418,0xa0000004,0xa9000000|2<<22|gap]+[0xaa000000|v for v in vals])
        b.begin(0)
        # Keep independent sampler active over the physical burst. BRPIN waits
        # for its lane-1 trigger, after the PC has entered USER2 mode.
        total=int(n*(max(per*10,gap+240)+100)/sym)+30
        wave=[0,2,2]+[0x22]*24+[0x20]*total+[0x22]*20+[2]*3
        cap=async_link.send(b.link,wave,div)
        h13=b.page(13);h14=b.page(14);h15=b.page(15)
        assert ((h13>>16)&255,(h13>>8)&255,h13&255)==(n,n,0),hex(h13)
        assert not h14&0x1c0,(hex(h14),hex(h13))
        assert b.status()[0]==0xa1
        b.words([0xa9000000,0xa0000000,b.frame(11)]);s,r,f,rows=b.finish()
        # An independent asynchronous receiver decodes every frame. Quantized
        # sample position has <= one USB symbol error after each start.
        wire=[v&1 for v in cap];last=-1;options=[];starts=[];bps=per/sym
        for _ in vals:
            k=next(j for j in range(max(1,last),len(wire)) if wire[j-1] and not wire[j])
            # The first low observation only locates START in a one-symbol
            # interval. Exclude hypotheses assigning different observed levels
            # to the same bit. This does not consult the launched byte.
            candidates=set()
            for phase in range(129):
                origin=k-1+phase/128;values=[set() for _ in range(10)]
                for j in range(k-1,min(len(wire),k+int(10*bps)+2)):
                    bpos=(j-origin)/bps
                    if 0<=bpos<10 and abs(bpos-round(bpos))>.015:values[int(bpos)].add(wire[j])
                if any(len(v)!=1 for v in values) or values[0]!={0} or values[9]!={1}:continue
                candidates.add(sum(next(iter(v))<<i for i,v in enumerate(values[1:9])))
            assert candidates,(baud,k,wire[max(0,k-1):k+20])
            options.append(sorted(candidates));starts.append(k)
            last=k+int(9.6*bps)
        # Verify exact core-clock timing on the separately stored trace.
        starts_pin=[];end=-1;physical=[]
        for p,z in zip(rows,rows[1:]):
            if z.t<end or not p.pins&1 or z.pins&1 or not z.oe&1:continue
            start=z.t;starts_pin.append(start)
            samples=[next(y for y in reversed(rows) if y.t<=start+per*i+per//2).pins&1 for i in range(10)]
            assert samples[0]==0 and samples[9]==1
            physical.append(sum(v<<i for i,v in enumerate(samples[1:9])));end=start+per*10
        gaps=[y-x-10*per for x,y in zip(starts_pin,starts_pin[1:])]
        info.update(direction='transmit',baud=baud,source=vals,clock_decoded=physical,usb_decoded_candidates=options,
                    gap_clocks=gaps,host_gap_clocks=gap,host_half_sclk_clocks=4,
                    adapter_symbol_clocks=sym,registers=[h13,h14,h15],flags=f,
                    trace=[[z.t,z.raw] for z in rows])
        assert s==0xa0 and vals==physical and all(v in q for v,q in zip(vals,options)),(baud,slow,options,vals,physical)
        if bps>=3:assert all(len(q)==1 for q in options),options
        if not slow:assert all(g==0 for g in gaps),gaps
        else:assert max(gaps)>0 and all(g>=0 for g in gaps),gaps
      run_logged(c,f'traffic/tx/{baud}/gap{gap}/{n}/{idx}',tx)
    c.last_status=None
