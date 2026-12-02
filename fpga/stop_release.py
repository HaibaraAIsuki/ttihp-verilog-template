"""Compare old and new firmware when SDA rises late only at the final I2C STOP."""
from extra import run_logged
from peers import i2c_source,wait,drive,hold


def suite(c,num):
    from tools import programs as fw
    from tools.assembler import assemble
    b=c.b
    for read in (False,True):
      for khz in (100,400):
        for filtered in (False,True):
          for nack in (0,1):
           for delay in (0,12,100,495,520,None):
            for fix in (False,True):
             def run(info):
                img=assemble((fw.i2c_source if fix else fw.i2c_source_v2)(read,0x52,khz))
                code=i2c_source(read,0x96,nack=nack)[:-1]
                if nack:code+=[wait(1,1),wait(1,0)]
                # The target's normal SDA operation is complete. Hold the
                # line only after the controller drives it low to prepare STOP.
                code+=[wait(2,2,oe=True)]
                if delay!=0:
                    code += [drive(2,0),wait(2,0,oe=True)]
                    if delay is not None: code += [hold(delay-1),drive(0,0)]
                code.append(0)
                b.load(img,0x33 if filtered else 3);b.peer(code)
                s,r,flags,rows=b.run(0xa5)
                stop_drive=[rr.t for p,rr in zip(rows,rows[1:]) if p.oe&2 and not rr.oe&2 and rr.pins&1]
                assert len(stop_drive)==1,(case,stop_drive)
                release=stop_drive[0]
                stops=[rr.t for p,rr in zip(rows,rows[1:]) if (p.pins&3,rr.pins&3)==(1,3) and rr.t>=release]
                assert len(stops)==int(delay is not None),(case,stops)
                end=next(rr.t for rr in rows if rr.status&6)
                observed_delay=stops[0]-release if stops else None
                remaining=end-stops[0] if stops else None
                # These selected gaps are clearly on either side of the
                # timeout. Boundary sweeps are separate from this A/B test.
                timed_out=delay is None or delay>=520
                expected=0xa4 if nack or (fix and timed_out) else 0xa2
                assert s==expected,(case,observed_delay,s,expected)
                assert r==(0x96 if read and not nack and s==0xa2 else 0)
                assert all(not v.oe&v.val&3 for v in rows) and not flags&((1<<17)|(1<<14))
                min_free=235 if khz==100 else 65
                if fix and not timed_out:
                    assert remaining>=min_free,(case,remaining,min_free)
                if not fix and delay is not None and delay>=100:
                    assert remaining<min_free,(case,remaining,min_free)
                info.update(fixed=fix,read=read,khz=khz,filtered=filtered,address_nack=nack,firmware_words=img,
                            peer_words=code,nominal_hold=delay,measured_rise_delay=observed_delay,
                            device_release=release,observed_stop=stops,terminal_status_sample=end,bus_free_before_terminal=remaining,
                            expected_status=expected,status=s,result=r,flags=flags,trace=[[v.t,v.raw] for v in rows])
             case=f'stop_rise/{"new" if fix else "old"}/{"read" if read else "write"}/{khz}/filter{int(filtered)}/nack{nack}/delay{delay}'
             run_logged(c,case,run)
    c.last_status=None
