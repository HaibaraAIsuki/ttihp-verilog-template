"""Measure limits at core-clock resolution using the independent FPGA peer."""
from extra import run_logged
from peers import drive,hold,wait,i2c_source,uart_source


def suite(c,num):
    from tools import programs as fw
    from experiments.v2.firmware import assemble,uart_rearm_source
    b=c.b
    for filtered in (False,True):
        for cycles in range(501,513):
            def stretch(info):
                img=fw.i2c_write(0x52,400); code=i2c_source(False,stretch=cycles)
                b.load(img,0x33 if filtered else 3);b.peer(code)
                s,r,flags,rows=b.run(0x55)
                # Measure the external hold from the same actual transition the
                # core sees, independent of how many host script clocks were used.
                i=next(i for i,(p,rr) in enumerate(zip(rows,rows[1:]),1)
                       if p.oe&1 and not rr.oe&1 and rr.peer&1 and not rr.pins&1)
                j=next(j for j in range(i+1,len(rows)) if rows[j].pins&1)
                measured=rows[j].t-rows[i].t
                boundary=506 if filtered else 509
                info.update(image_words=img,peer_words=code,filtered=filtered,measured_stretch=measured,
                            limit=boundary,status=s,result=r,flags=flags,trace=[[v.t,v.raw] for v in rows])
                assert s==(0xa2 if measured<=boundary else 0xa4),(measured,boundary,s)
            run_logged(c,f'margin/i2c_stretch/filter{filtered}/hold{cycles}',stretch)
    for mode in range(4):
        for filtered in (False,True):
            for lead in range(18,30):
                def spi(info):
                    img=fw.spi(mode)
                    code=[wait(8,0),hold(lead+(25 if mode&1 else 0)),drive(4,4),0]
                    b.load(img,0x40 if filtered else 0);b.peer(code,init=(4,0,8|mode>>1))
                    s,r,flags,rows=b.run(0)
                    edge=next(rr.t for p,rr in zip(rows,rows[1:]) if not rr.pins&8 and (p.pins^rr.pins)&1
                              and (rr.pins&1)==(mode>>1 if mode&1 else 1-(mode>>1)))
                    change=next(rr.t for p,rr in zip(rows,rows[1:]) if not p.pins&4 and rr.pins&4)
                    setup=edge-change; want=255 if setup>=(5 if filtered else 2) else 127
                    info.update(image_words=img,peer_words=code,filtered=filtered,setup_clocks=setup,
                                status=s,result=r,expected=want,flags=flags,trace=[[v.t,v.raw] for v in rows])
                    assert (s,r)==(0xa2,want),(mode,filtered,lead,setup,r,want)
                run_logged(c,f'margin/spi_miso/mode{mode}/filter{filtered}/offset{lead}',spi)
    for w in range(210,223):
        def uart(info):
            img=assemble(uart_rearm_source())
            code=[hold(32),drive(2,0),hold(w-1),drive(2,2),hold(11*434)]+uart_source(0xa5,434,16)
            b.load(img);b.peer(code,init=(2,2,15));s,r,flags,rows=b.run(0)
            trans=[rr.t for p,rr in zip(rows,rows[1:]) if (p.pins^rr.pins)&2]
            width=trans[1]-trans[0]
            want=0xff if width>=218 else 0xa5
            info.update(image_words=img,peer_words=code,measured_start_low=width,
                        status=s,result=r,expected=want,flags=flags,trace=[[v.t,v.raw] for v in rows])
            assert (s,r)==(0xa2,want),(width,r,want)
        run_logged(c,f'margin/uart_start/low{w}',uart)
    c.last_status=None
