"""Two-entry queue use on the board with continuous 8N1 programs."""
import time
import async_link
from extra import run_logged, calibrate
from peers import bits, byte


def uart_suite(c,num):
    from experiments.v3 import firmware as fw
    b=c.b; rng=c.rng
    # The serial link uses a separate oscillator. Calibrate symbol length from
    # FPGA timestamps before generating fractional UART bit widths.
    div=3; sym=calibrate(c,div)
    for i in range(12+num):
        frames=3 if i%4==3 else 2
        baud=(115200,9600)[i%2]; per=round(50e6/baud)
        vals=[rng.randrange(256) for _ in range(frames)]
        def rx(info):
            img=fw.assemble(fw.uart_rx(per))
            syms=[0,2,2]+[0x22]*32
            for data in vals:
                # No idle gap between stop and next start.
                for k,v in enumerate([0]+bits(data,8,False)+[1]):
                    syms += [0x20|v<<1] * (round((k+1)*per/sym)-round(k*per/sym))
            syms += [0x22]*16+[2]*3
            b.load(img,0); b.peer([]); b.words([0xa0000004]); b.begin(0)
            async_link.send(b.link,syms,div)
            status,r=b.status()
            page=b.page(7)
            info.update(image_words=img,stream=vals,baud=baud,divider=div,symbol_cycles=sym,
                        status=status,fifo_before=page)
            assert (status,page&0xffff)==(0xa4 if frames==3 else 0xa1,(0x0900 if frames==3 and c.rev==4 else 0x0b00)|vals[0]),(status,hex(page),vals)
            b.words([b.frame(9)])
            page=b.page(7); info['fifo_after_pop']=page
            if frames==3:
                # v3 retains both slots; the fault gate blocks RXPOP.
                if c.rev==3:
                    assert page&0xffff==0x0b00|vals[0],(hex(page),vals)
                else:
                    assert page&0xffff==0x0500|vals[1],(hex(page),vals)
                    b.words([b.frame(9)])
                    assert b.page(7)&0xffff==0
            else:
                assert page&0xffff==0x0700|vals[1],(hex(page),vals)
                b.words([b.frame(9),b.frame(6)])
            s,r,f,rows=b.finish(); assert s==0xa4 and rows[-1].oe==0
            info.update(flags=f,trace=[[row.t,row.raw] for row in rows])
        run_logged(c,f'stream/uart_rx/{baud}/n{frames}/{bytes(vals).hex()}',rx)
        def tx(info):
            img=fw.assemble(fw.uart_tx(per))
            b.load(img); b.peer([])
            b.words([b.frame(8,vals[0]),b.frame(8,vals[1])]); b.begin(0); time.sleep(.004)
            assert b.status()[0]==0xa1
            assert b.page(7)&0xffff==0x0200
            b.words([b.frame(6)]); s,r,f,rows=b.finish()
            info.update(image_words=img,stream=vals[:2],baud=baud,status=s,flags=f,
                        trace=[[r.t,r.raw] for r in rows])
            assert s==0xa4 and rows[-1].oe==0
            start=next(r.t for p,r in zip(rows,rows[1:]) if p.pins&1 and not r.pins&1)
            for j,val in enumerate(vals[:2]):
                for k,expected in enumerate([0]+bits(val,8,False)+[1]):
                    t=start+per*(10*j+k)+per//2
                    x=next(r for r in reversed(rows) if r.t<=t)
                    assert x.oe&1 and x.pins&1==expected,(j,k,val,x)
            assert all(r.pins&1 for r in rows if start+20*per<=r.t and r.oe)
        run_logged(c,f'stream/uart_tx/{baud}/{bytes(vals[:2]).hex()}',tx)
    c.last_status=None
