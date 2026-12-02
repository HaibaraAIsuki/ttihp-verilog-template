"""Board-only I2C bus recovery with a separate open-drain fault injector."""
from extra import run_logged
from peers import wait,drive,hold


def suite(c,num):
    from tools.i2c_recovery import bus_clear_image
    b=c.b
    for khz in (100,400):
        for filtered in (False,True):
            for case in ['idle','scl_initial','sda_dead'] + [f'release{n}' for n in range(1,10)] + [
                    'stretch_ok','stretch_dead','stop_scl_dead','stop_sda_dead','sda_late','scl_both_low']:
                def run(info):
                    img=bus_clear_image(khz); init=2
                    prog=[];recovered=True;need_stop=True;want=0
                    def pulse():return [wait(1,0),wait(1,1)]
                    if case=='idle':init=0;need_stop=False
                    elif case in ('scl_initial','scl_both_low'):
                        init=1 if case=='scl_initial' else 3; recovered=False;need_stop=False
                    elif case=='sda_dead':recovered=False;need_stop=False;want=9
                    elif case=='sda_late':
                        # Simultaneously-held SDA persists through all 9 pulses
                        # and part of its last bounded WAIT, then floats.
                        want=9;prog=pulse()*9+[hold(400 if khz==100 else 175),drive(0,0)]
                    else:
                        n=int(case[7:]) if case.startswith('release') else 3
                        count=n-1
                        prog=pulse()*count+[wait(1,0)]
                        if case.startswith('stretch'):
                            # Hold SCL low after DUT has released it on pulse n.
                            prog += [drive(3,0),wait(1,0,oe=True)]
                            if case=='stretch_dead':
                                want=n-1;recovered=False;need_stop=False
                            else:
                                # Release SDA under low SCL, then release SCL.
                                prog += [hold(200),drive(1,0),hold(4),drive(0,0)]
                                want=n
                        else:
                            prog += [hold(15),drive(0,0)];want=n
                            if case=='stop_scl_dead':
                                prog += [wait(1,1),wait(3,0,oe=False),drive(1,0)]
                                recovered=False;need_stop=False
                            if case=='stop_sda_dead':
                                prog += [wait(2,2,oe=True),drive(2,0)]
                                recovered=False;need_stop=False
                    prog.append(0)
                    b.load(img,0x33 if filtered else 3)
                    # Establish stable external lines before START; peer.clear
                    # drives the previously loaded idle state on its clock edge.
                    b.peer([],init=(init,0,15));b.peer(prog,init=(init,0,15))
                    s,r,flags,rows=b.run(0)
                    rises=[rr for p,rr in zip(rows,rows[1:]) if not p.pins&1 and rr.pins&1]
                    stop=[rr for p,rr in zip(rows,rows[1:]) if (p.pins&3,rr.pins&3)==(1,3)
                          and p.oe&2 and not rr.oe&2]
                    ended=rows[-1].oe==0
                    observed=[rr.t for rr in rises if not rr.oe&2]
                    info.update(case=case,khz=khz,filtered=filtered,status=s,result=r,flags=flags,
                                expected_recovery_pulses=want,recovery_rises=observed,device_stops=[v.t for v in stop],
                                image_words=img,peer_words=prog,initial_external_low_mask=init,
                                trace=[[v.t,v.raw] for v in rows])
                    assert (s,r)==(0xa2 if recovered else 0xa4,0),(s,r,case)
                    assert ended and all(not v.oe&v.val&3 for v in rows)
                    assert not flags & ((1<<17)|(1<<14)),(hex(flags),hex(b.page(3)))
                    assert len(observed)==want and len(stop)==int(need_stop),(len(observed),len(stop),want,case)
                    if want>=2:assert min(b0-a for a,b0 in zip(observed,observed[1:]))>=(500 if khz==100 else 125)
                    if need_stop:
                        assert len(rises)==want+1 and rises[-1].oe&2
                        assert stop[0].t-rises[-1].t>=(200 if khz==100 else 30)
                    if case=='idle':assert all(not v.oe for v in rows)
                    if case in ('scl_initial','scl_both_low','sda_dead'):assert all(not v.oe&2 for v in rows)
                run_logged(c,f'bus_clear/{khz}/filter{int(filtered)}/{case}',run)
    c.last_status=None
