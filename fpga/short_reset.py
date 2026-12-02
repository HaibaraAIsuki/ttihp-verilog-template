"""Compare independent USB reset/selection pulses with the guarded wrapper."""
import async_link
from extra import run_logged,calibrate


def suite(c,num,guarded):
    b=c.b;rng=c.rng
    cal={div:calibrate(c,div) for div in (0,1,3)}
    for which in ('reset','deselect'):
     mode=1 if which=='reset' else 2
     for div in (0,1,3):
      for idx in range(64+num):
        def run(info):
            # Drive a high output and retain live host data in a sealed image.
            im=[0x2111,0x9001];from v4c import crc
            b.load(im);b.words([b.frame(13,crc(im)),b.frame(8,0x37)])
            b.peer([],init=(0,0,1));b.words([0xa0000036,0xac000000|mode])
            b.begin(0);assert b.status()[0]==0xa1 and b.page(7)>>8&0x80
            wave=[0]*(3+rng.randrange(9))+[0x5a,0,0,1<<rng.randrange(8),0]+[0]*8
            async_link.send(b.link,wave,div)
            guard_flags=b.page(8);st=b.status()[0];qs=b.page(7)>>8&255
            assert guard_flags==(0x47524400|mode<<1|1),hex(guard_flags)
            b.words([b.frame(11)]);end,result,flags,rows=b.finish()
            assert (end,result)==(0xa0,0)
            peak=None;dur=[];releases=[]
            for p,z in zip(rows,rows[1:]):
                if not p.pins&8 and z.pins&8:peak=z.t
                if p.pins&8 and not z.pins&8:assert peak is not None;dur.append(z.t-peak)
                if p.oe&1 and not z.oe&1:releases.append(z.t)
            assert len(dur)<=1
            # Internal capture is synchronous and may have zero samples of a
            # short pulse; a separate asynchronous latch proves emission.
            dropped=not bool(qs&0x80)
            assert (st,qs)==((0xa0,2) if dropped else (0xa1,0x92)),(st,qs)
            if guarded or div>=1:assert dropped,(which,idx,div,dur,st,qs)
            b.words([0xac000000,0xa0000000,b.frame(5,len(im))])
            rest=b.status()[0]
            assert rest==(0xa4 if dropped else 0xa1),(rest,dropped)
            b.words([b.frame(11)])
            info.update(event=which,guarded=guarded,adapter_divider=div,symbol_clocks=cal[div],
                        inferred_pulse_ns=cal[div]*20/16,async_emission_latch=guard_flags&1,
                        sampled_pulse_widths=dur,release_cycles=releases,reset_detected=dropped,
                        post_pulse_status=st,post_pulse_queue=qs,stale_start_status=rest,
                        flags=flags,trace=[[z.t,z.raw] for z in rows])
        run_logged(c,f'short_reset/{which}/div{div}/{idx}',run)
    c.last_status=None


def half_cycles(c,num,guarded):
    from v4c import crc
    b=c.b
    for mode in (1,2):
     for phase in (0,1):
      for n in range(20+num):
        def run(info):
            im=[0x2111,0x9001]
            b.load(im);b.words([b.frame(13,crc(im)),b.frame(8,0x37)])
            b.peer([],init=(0,0,1));b.words([0xa0000036,0xac000000|mode]);b.begin(0)
            assert b.status()[0]==0xa1
            b.words([0xad000000|phase]);st=b.status()[0];q=b.page(7)>>8&255
            latch=b.page(8);assert latch==0x47524400|mode<<1|1
            b.words([b.frame(11)]);_,_,flags,rows=b.finish()
            dropped=not q&128
            assert (st,q)==((0xa0,2) if dropped else (0xa1,0x92))
            assert dropped==(guarded or phase==1),(guarded,mode,phase,st,q)
            widths=[];begin=None
            for p,z in zip(rows,rows[1:]):
                if not p.pins&8 and z.pins&8:begin=z.t
                if p.pins&8 and not z.pins&8:widths.append(z.t-begin)
            assert widths==([] if phase==0 else [1]),(phase,widths)
            b.words([0xac000000,0xa0000000,b.frame(5,len(im))]);restarted=b.status()[0]
            assert restarted==(0xa4 if dropped else 0xa1)
            b.words([b.frame(11)])
            info.update(guarded=guarded,event='reset' if mode==1 else 'deselect',phase='high-half' if phase==0 else 'low-half',
                        method='FPGA flip-flop toggled on one clock edge and sampled on the opposite edge',
                        nominal_pulse_ns=10,async_emission_latch=latch&1,sampled_pulse_widths=widths,
                        reset_detected=dropped,post_pulse_status=st,post_pulse_queue=q,stale_start_status=restarted,
                        flags=flags,trace=[[z.t,z.raw] for z in rows])
        run_logged(c,f'half_reset/{"reset" if mode==1 else "deselect"}/phase{phase}/{n}',run)
    c.last_status=None
