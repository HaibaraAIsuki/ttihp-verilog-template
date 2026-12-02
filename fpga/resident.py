"""Exercise the 256-word synchronous-memory candidate on the board, including address 255."""
import hashlib
import time
from extra import run_logged, observed
from peers import i2c_source,i2c_decode,i2c_timing,spi_source,spi_check,jtag_source,jtag_check,uart_source,pulse_source


def suite(c,num):
    from tools import programs as fw
    from tools.resident import link
    b=c.b; rng=c.rng
    for batch in range(2+num//4):
        mode=rng.randrange(4); addr=rng.randrange(8,120); ir=rng.randrange(16)
        n=rng.randrange(1,9)
        sources=[('uart',fw.uart_rx_source()),('spi',fw.spi_source(mode)),
                 ('i2c',fw.i2c_source(True,addr,400)),('jtag',fw.jtag_source(n,ir,4)),
                 ('pulse',fw.pulse_rx_source()),
                 ('parkable','again:\nDRIVE 1,0,1\nDELAY 2400\nDRIVE 1,1,1\nDELAY 2400\nCHECKPOINT\nJUMP again'),
                 ('bad_jump','END'),('bad_call','END'),('bad_branch','END')]
        rng.shuffle(sources)
        first,_=link(sources)
        # Put an intentional fall-through at 255; a preceding valid program
        # executes a real CALL to the subroutine at 254 and returns safely.
        sources += [('padding','END\n'*(250-len(first))),
                    ('upper','CALL sub\nEND\nEND\nEND\nsub:\nRET'),
                    ('tail','END')]
        image,segments=link(sources)
        for label,insn in [('bad_jump',0x9000),('bad_call',0xb000),('bad_branch',0xd000)]:
            at=segments[label]['first']
            image[at]=insn | ((at-1)&255)
        image[255]=0x2111
        assert len(image)==256 and segments['upper']=={'first':250,'last':254}
        t0=time.monotonic_ns(); b.load(image); elapsed=time.monotonic_ns()-t0
        digest=hashlib.sha256(bytes(y for w in image for y in (w>>8,w&255))).hexdigest()
        def window(name,od):
            seg=segments[name]
            return [b.frame(10,seg['last']<<8|seg['first']),b.frame(3,od)]
        def common(info):
            info.update(resident_sha256=digest,segments=segments,initial_load_ns=elapsed,
                        image_words=image)
        def try_proto(name):
            tx=rng.randrange(256); rx=rng.randrange(256)
            if name=='uart': img=uart_source(rx,434,rng.randrange(48,380)); init=(2,2,15); od=0; want=rx
            if name=='spi': img=spi_source(mode,rx);init=(4,0,12|mode>>1);od=0;want=rx
            if name=='i2c': img=i2c_source(True,rx,stretch=rng.randrange(0,490));init=(0,0,15);od=3;want=rx
            if name=='jtag': img=jtag_source(rx,n,4);init=(8,0,0);od=0;want=(rx&((1<<n)-1))<<(8-n)
            if name=='pulse': img=pulse_source(rx);init=(1,0,0);od=0;want=rx
            def execute(info):
                common(info); info.update(tx=tx,peer_words=img,peer_idle=init,od=od,expected=want)
                b.peer(img,init)
                t0=time.monotonic_ns()
                frames=window(name,od)+[b.frame(4,tx),b.frame(5,len(image))]
                b.words(frames)
                info.update(select_to_start_usb_ns=time.monotonic_ns()-t0,host_frames=frames)
                time.sleep(.004); s,r,rows=observed(info,b)
                assert (s,r)==(0xa2,want),(hex(s),r,want)
                if name=='spi': spi_check(rows,mode,tx,rx)
                if name=='i2c':
                    assert i2c_decode(rows)==['S',(addr<<1,0),(tx,0),'Sr',(addr<<1|1,0),(rx,1),'P']
                    i2c_timing(rows,400)
                if name=='jtag': jtag_check(rows,tx,rx,ir,n,4)
            run_logged(c,f'resident/{batch}/{name}/{tx:02x}/{rx:02x}',execute)
        names=['uart','spi','i2c','jtag','pulse']
        pairs=[(a,d) for a in names for d in names if a!=d]; rng.shuffle(pairs)
        for a,d in pairs:
            try_proto(a); try_proto(d)
        def coop(info):
            common(info); b.peer([]); b.words(window('parkable',0)); b.begin(0)
            assert b.status()[0]==0xa1
            t0=time.monotonic_ns(); b.words([b.frame(12)]); d=time.monotonic_ns()-t0
            time.sleep(.001); s,r,rows=observed(info,b)
            assert s==0xa2 and rows[-1].oe==0
            active=[r for r in rows if r.oe==1]
            # Stop only after the low and high phases that precede CHECKPOINT.
            highs=[r.t for p,r in zip(rows,rows[1:]) if p.oe==1 and r.oe==1 and not p.val&1 and r.val&1]
            end=next(r.t for p,r in zip(rows,rows[1:]) if p.oe==1 and not r.oe)
            assert active and highs and end-highs[-1]==2401,(end,highs)
            info.update(request_usb_ns=d,release_after_last_high=end-highs[-1])
        run_logged(c,f'resident/{batch}/cooperative_stop',coop)
        for name,stat in [('upper',0xa2),('tail',0xa4),('bad_jump',0xa4),('bad_call',0xa4),('bad_branch',0xa4)]:
            def edge(info):
                common(info); b.peer([]); b.words(window(name,0)); b.begin(0); time.sleep(.001)
                s,r,rows=observed(info,b); assert s==stat,(name,s)
                if name=='tail': assert any(r.oe==1 for r in rows)
                b.words([b.frame(11)]) # PARK retains the image, clears the fault
                assert b.status()==(0xa0,0)
            run_logged(c,f'resident/{batch}/range/{name}',edge)
        def reload_guard(info):
            common(info); b.words([0x70000000,0x70000001,b.frame(5,len(image))])
            assert b.status()==(0xa4,0)
            b.words([b.frame(11),b.frame(5,len(image))])
            assert b.status()==(0xa4,0)
            info.update(after_deselect='start rejected after PARK until image reload')
        run_logged(c,f'resident/{batch}/deselect_invalidates',reload_guard)
    c.last_status=None
