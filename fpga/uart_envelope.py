"""Measure clock mismatch and jitter, including wrong bytes that have a valid stop."""
from extra import run_logged
from peers import uart_source


def suite(c,num):
    from tools.programs import uart_rx
    b=c.b
    for baud,per in ((115200,434),(9600,5208)):
     img=uart_rx(baud)
     for permille in (-70,-60,-55,-50,-45,-40,0,40,45,50,55,60,70):
      for step in range(256):
        # Scrambled deterministic ordering still visits each byte exactly once.
        val=(step*149+37)&255
        def run(info):
            duration=round(per*(1+permille/1000));phase=16+(step*173)%440
            b.load(img);b.peer(uart_source(val,duration,phase),init=(2,2,15))
            s,r,f,rows=b.run(0,wait=.0016 if baud==9600 else .00018)
            start=next(rr.t for p,rr in zip(rows,rows[1:]) if p.pins&2 and not rr.pins&2)
            def rx(t):return next(rr for rr in reversed(rows) if rr.t<=t).pins>>1&1
            # A three-clock uncertainty band covers the capture/sync origin.
            # Cases near a boundary are retained with all candidate outcomes.
            allowed=set()
            for skew in range(-3,4):
                observed=[rx(start+(per//2)+i*per+skew) for i in range(10)]
                if observed[0] or not observed[9]:allowed.add((0xa4,0))
                else:allowed.add((0xa2,sum(v<<i for i,v in enumerate(observed[1:9]))))
            assert (s,r) in allowed,(baud,val,permille,allowed,s,r)
            outcome='framing_fault' if s==0xa4 else ('correct' if val==r else 'silent_wrong')
            info.update(baud=baud,period=per,requested_width_permille=permille,realized_bit_clocks=duration,phase=phase,
                        transmitted=val,status=s,result=r,model_outcomes=sorted(allowed),outcome=outcome,
                        flags=f,trace=[[rr.t,rr.raw] for rr in rows])
            if -40<=permille<=40:assert outcome=='correct',(baud,permille,val,r,s)
        run_logged(c,f'uart_clock_error/{baud}/{permille:+}/{val:02x}',run)
    c.last_status=None
