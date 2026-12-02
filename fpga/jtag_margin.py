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


def aperture(c,num):
    """Replay exact externally driven validity windows that end on TCK rising."""
    from tools import programs as fw
    from tools.jtag_timing import margin_scan_image
    from peers import drive
    b=c.b
    for moved in (False,True):
      for filt in (False,True):
        img=margin_scan_image(filtered=filt) if moved else fw.jtag_scan()
        b.load(img,0x80 if filt else 0)
        b.peer([hold(64),drive(8,8),0],init=(8,0,0))
        s,r,f,ref=b.run(0x96)
        assert s==0xa2
        tcp=next(rr.t for p,rr in zip(ref,ref[1:]) if not p.pins&8 and rr.pins&8)
        offset=tcp-64
        def dr(tr):
            state=0;dest=[]
            for p,rr in zip(tr,tr[1:]):
                if rr.oe&1 and not p.pins&1 and rr.pins&1:
                    if state==4:dest.append(rr.t)
                    state=TAP[state][(rr.pins>>1)&1]
            assert state==1 and len(dest)==8
            return dest
        clocks=dr(ref);req=(4 if filt else 1) if moved else (8 if filt else 5)
        for val in (0,255,0x55,0xaa,0x81):
          for width in range(1,11):
            def run(info):
                events={}
                for t,bit in zip(clocks,bits(val,8,False)):
                    events[t-15]=1-bit
                    events[t-width]=bit
                    events[t]=1-bit
                prog=[];cycle=offset;level=0
                for t,v in sorted(events.items()):
                    if v==level:continue
                    assert t>=cycle
                    if t>cycle:prog+=[hold(t-cycle)]
                    prog+=[drive(8,v<<3)];cycle=t+1;level=v
                prog.append(0)
                b.load(img,0x80 if filt else 0);b.peer(prog,init=(8,0,0))
                s,r,f,rows=b.run(0x96)
                observed=dr(rows);assert observed==clocks,(clocks,observed)
                def wire(t):return (next(z for z in reversed(rows) if z.t<=t).pins>>3)&1
                for t,v in zip(observed,bits(val,8,False)):
                    assert [wire(t-width-1),wire(t-width),wire(t-1),wire(t)]==[1-v,v,v,1-v],(t,width)
                want=val if width>=req else val^255
                info.update(firmware_words=img,peer_words=prog,moved=moved,filtered=filt,required_setup=req,
                            physical_setup=width,external_tdo=val,got=r,return_expected=want,
                            tdo_valid_ends_at='TCK rising',measured_script_offset=offset,dr_rise_cycles=observed,
                            status=s,flags=f,trace=[[v.t,v.raw] for v in rows])
                assert s==0xa2 and r==want,(moved,filt,width,r,want)
                assert not f&((1<<17)|(1<<14))
            run_logged(c,f'tdo_aperture/{"new" if moved else "old"}/filter{int(filt)}/data{val:02x}/setup{width}',run)
    c.last_status=None
