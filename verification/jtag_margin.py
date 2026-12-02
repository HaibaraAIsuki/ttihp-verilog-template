"""Measure RAW TDO capture aperture on complete TAP scans with a programmed peer."""
import argparse
from collections import Counter
from pathlib import Path
from tools.programs import jtag_scan
from tools.jtag_timing import margin_scan_image
from verification.engine_sim import Engine, check_terminal
from verification.protocols import TAP


def scan(d, image, filtered, payload, reply, *, before, after=0, initial='reset',
         width=8, ir=2, ir_width=4):
    """Present TDO only in [rise-before,rise+after), otherwise invert it.

    First pass discovers the master clock schedule with a functional, ordinary
    TAP whose TDO changes on falling edges. Second pass uses an independent
    TDO window around each shift rising edge. Window offsets are measured from
    the output transition in engine clock ticks. Everything in the second pass
    depends on visible pins; timing is not obtained from an internal counter.
    """
    def observe(script=None):
        d.load(image,0x80 if filtered else 0);d.pins(255);d.step(8);d.start(payload)
        start=d.time;tdo=1;tap=initial;irs=0;ds=0
        last_tck=0;edges=[];dr=[];ir_up=[];dr_up=[]
        events=dict(script or [])
        while d.state>>24==1:
            n=d.time-start
            state=d.state;oe=(state>>8)&255;out=state&255
            assert oe in (0,7)
            tck=oe&out&1
            if tck!=last_tck:
                edges.append((n,tck))
                if tck:
                    tdi=(out>>2)&1;tms=(out>>1)&1
                    if tap=='capture_ir':irs=1
                    elif tap=='shift_ir':irs=(irs>>1)|(tdi<<(ir_width-1))
                    elif tap=='capture_dr':ds=reply
                    elif tap=='shift_dr':
                        dr.append((n,ds&1))
                        ds=(ds>>1)|(tdi<<(width-1))
                    tap=TAP[tap][tms]
                    if tap=='reset':dr.clear();ir_up.clear();dr_up.clear()
                else:
                    if tap=='update_ir':ir_up.append(irs)
                    if tap=='update_dr':dr_up.append(ds)
                    if script is None and tap=='shift_dr':tdo=ds&1
                last_tck=tck
            if n in events:tdo=events[n]
            d.pins(0xf7|(tdo<<3))
            stop=min([n+200]+[i for i in events if i>n])
            d.step(stop-n,watch=True)
        got=(d.state>>16)&255
        check_terminal(d.state,got)
        assert ir_up==[ir] and dr_up==[payload & ((1<<width)-1)] and tap=='idle',(ir_up,dr_up,tap)
        assert len(dr)==width and all(b[0]-a[0]>=25 for a,b in zip(edges,edges[1:]))
        return got,dr,edges
    first,dr,edges=observe()
    assert first==(reply&((1<<width)-1))<<(8-width)
    # Set complement well before the specified window, to make a premature
    # update observable for repeated 0 or 1 bits as well as alternating data.
    script=[]
    for n,b in dr:
        script.extend([(n-19,1-b),(n-before,b),(n+after,1-b)])
    second,dr2,edges2=observe(script)
    assert dr==dr2 and edges2==edges
    return first,second


def campaign(d):
    summary=Counter()
    for filtered in False,True:
        expected_old=8 if filtered else 5
        for name,words in [('old',jtag_scan()),('new',margin_scan_image(filtered=filtered))]:
            for early in range(11):
                good=0
                for r in (0x55,0xaa,0x81,0x00,0xff):
                    a,b=scan(d,words,filtered,0xb1,r,before=early)
                    good+=a==b
                print(f'OBS filtered={int(filtered)} {name} before={early} after=0 correct={good}/5')
                wanted=expected_old if name=='old' else (4 if filtered else 1)
                assert good==(5 if early>=wanted else 0),(name,filtered,early,good,wanted)
                summary[name]+=5
    print('PASS',dict(summary))
    return summary


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--library',type=Path,default=Path('runs/verification/suite/v4d/engine/engine.so'))
    a=p.parse_args();d=Engine(a.library)
    try:campaign(d)
    finally:d.close()


if __name__=='__main__':main()
