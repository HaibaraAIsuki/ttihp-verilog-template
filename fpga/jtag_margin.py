"""Measure the JTAG return-data setup boundary against every actual scan edge."""
from extra import run_logged
from peers import jtag_source,hold,TAP,bits,jtag_check,byte


def suite(c,num):
    from tools import programs as fw
    b=c.b
    for rx in (0x55,0xaa,0x81):
      for filt in (False,True):
       for lag in range(14,28):
        def capture(info):
            img=fw.jtag_scan();prog=[]
            for op in jtag_source(rx):
                if op>>20==1:prog.append(hold(lag))
                prog.append(op)
            b.load(img,0x80 if filt else 0);b.peer(prog,init=(8,0,0));s,r,f,rows=b.run(0x96)
            # Reconstruct the external TAP solely from its four resolved wires.
            state=0; edges=[]; change=None;previous=0
            for p,rr in zip(rows,rows[1:]):
                if rr.oe&1 and not p.pins&1 and rr.pins&1:
                    if state==4:edges.append(rr.t)
                    state=TAP[state][(rr.pins>>1)&1]
            assert len(edges)==8 and state==1
            def level(t):return (next(z for z in reversed(rows) if z.t<=t).pins>>3)&1
            # This scanner samples BEFORE CALL clock and its rising DRIVE.
            # CALL + DRIVE take two clocks. The registered input path makes
            # the observed TDO be the pin five clocks before the rise.
            samples=[level(t-(8 if filt else 5)) for t in edges]
            ideal=byte([level(t) for t in edges],False)
            want=byte(samples,False)
            ages=[]
            for t in edges:
                prior=[rr.t for p,rr in zip(rows,rows[1:]) if rr.t<=t and (rr.pins^p.pins)&8]
                ages.append(t-prior[-1] if prior else None)
            info.update(firmware_words=img,peer_words=prog,lag=lag,filtered=filt,remote=rx,
                        external_tdo_at_rise=ideal,settled_tdo=want,tdo_setup_clocks=ages,
                        dr_rise_cycles=edges,flags=f,status=s,result=r,trace=[[v.t,v.raw] for v in rows])
            assert s==0xa2 and r==want,(filt,lag,r,want,ages)
            assert not f&((1<<17)|(1<<14))
            jtag_check(rows,0x96,ideal)
        run_logged(c,f'jtag_setup/{rx:02x}/filter{int(filt)}/lag{lag}',capture)
    c.last_status=None
