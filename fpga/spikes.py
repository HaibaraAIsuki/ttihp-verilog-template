"""Short asynchronous pin pulses derived from the separate USB-adapter clock."""
from collections import Counter
import async_link
from extra import run_logged


def suite(c,num):
    b=c.b; rng=c.rng; hist=Counter()
    for i in range(6+num):
        for div in (1,3,9):
            for filt in (False,True):
                lane=i%4; idle=(i//2)%2; mask=1<<lane
                pos=rng.randrange(8)
                def run(info):
                    # Poll the input every engine edge. A rejected pulse leaves
                    # the program armed indefinitely until the host parks it.
                    prog=[0xd000|(lane<<10)|(idle<<9),0]
                    b.load(prog,mask<<4 if filt else 0); b.peer([],init=(0,0,15 if idle else 0))
                    b.words([0xa0000006|lane<<4|idle<<6])
                    b.begin(0)
                    wave=[0]*5+[0x5a,0,0,1<<pos,0]+[0]*8
                    async_link.send(b.link,wave,div)
                    s,r=b.status(); b.words([b.frame(11)])
                    end,result,flags,rows=b.finish()
                    assert end==0xa0 and r==0 and result==0
                    widths=[]
                    start=None
                    for p,rr in zip(rows,rows[1:]):
                        if (p.pins^rr.pins)&mask:
                            if bool(rr.pins&mask)!=bool(idle): start=rr.t
                            else:
                                assert start is not None,(rr.t,p.pins,rr.pins)
                                widths.append(rr.t-start); start=None
                    info.update(lane=lane,baseline=idle,configuration_filter=filt,divider=div,
                                bit_position=pos,pulses=widths,status_after_pulse=s,
                                flags=flags,trace=[[rr.t,rr.raw] for rr in rows])
                    assert len(widths)==1 and s in (0xa1,0xa2),(widths,s)
                    w=widths[0]; accepted=(s==0xa2)
                    assert 1<=w<=12,(div,w)
                    if not filt: assert accepted,(div,w)
                    # Around a 3/4-sample transition the synchronizer and this
                    # independent sampler may resolve different nearby edges.
                    if filt and w<=2: assert not accepted,(div,w)
                    if filt and w>=5: assert accepted,(div,w)
                    hist[(div,filt,w,accepted)]+=1
                    b.words([0xa0000000])
                run_logged(c,f'usb_spike/{i}/lane{lane}/div{div}/enable{filt}',run)
    print('Async pulse outcomes (divider, filter, sample width, accepted):',dict(hist),flush=True)
    c.last_status=None
