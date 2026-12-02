"""Drive a complete sealed-image, four-protocol session from a separately clocked PC."""
import time
import async_link
from extra import run_logged,observed
from peers import bits,uart_check,spi_check,i2c_decode,i2c_timing,jtag_check
from v4c import crc


def bus(link,commands,divider=3):
    symbols=[0]*4+[0x81]*6
    for cmd,arg in commands:
        symbols += [0x80]*2
        for v in bits(cmd<<16|arg,24,True):
            symbols += [0x80|v<<2,0x82|v<<2,0x80|v<<2]
        symbols += [0x81]*6
    positions=[]
    for page in (0,1,2,3):
        symbols += [0x81 | page<<3]*8
        positions.append(len(symbols)-3)
    cap=async_link.send(link,symbols,divider)
    return [cap[pos+2] for pos in positions]


def suite(c,num):
    from tools import programs as fw
    from tools.resident import link
    b=c.b; rng=c.rng
    for batch in range(1+num//8):
        mode=rng.randrange(4); addr=rng.randrange(8,120)
        items=[('uart_tx',fw.uart_tx_source()),('spi',fw.spi_source(mode)),
               ('i2c',fw.i2c_source(True,addr,400)),('jtag',fw.jtag_source())]
        rng.shuffle(items); image,segments=link(items)
        b.words([0x10000000,0xa2000001])
        def upload(info):
            frames=[(1,0)]+[(2,w) for w in image]+[(13,crc(image))]
            replies=[]
            for idx in range(0,len(frames),42):
                replies.append(bus(b.link,frames[idx:idx+42]))
            assert replies[-1][:3]==[0,0xa0,0x82],replies
            info.update(image_words=image,segments=segments,crc=crc(image),upload_frames=len(frames),
                        pages_after_chunks=replies)
        run_logged(c,f'system/{batch}/asynchronous_upload_and_seal',upload)
        for proto,source in items:
            tx=rng.randrange(256); ans=rng.randrange(256); start=rng.randrange(16)
            def xfer(info):
                b.words([0xa2000000]); init=(0,0,15)
                cfg=0; od=0; expect=0
                if proto=='spi': init=(0,0,8|(mode>>1)); cfg=2|mode<<4|ans<<8;expect=ans
                if proto=='i2c': cfg=3|ans<<8|addr<<16;expect=tx^ans;od=3
                if proto=='jtag': init=(0,0,0); cfg=1|start<<4|ans<<8;expect=ans
                b.peer([],init); b.words([0xa0000000|cfg,0xa2000001,0xc0000000])
                seg=segments[proto]; frames=[(10,seg['last']<<8|seg['first']),(3,od),(4,tx),(5,len(image))]
                immediate=bus(b.link,frames)
                time.sleep(.002)
                pages=bus(b.link,[])
                b.words([0xa2000000]); s,r,rows=observed(info,b)
                assert pages==[expect,0xa2,0x82,0],(pages,expect)
                assert (s,r)==(0xa2,expect)
                if proto=='uart_tx': uart_check(rows,tx,434)
                if proto=='spi': spi_check(rows,mode,tx,ans)
                if proto=='i2c':
                    events=i2c_decode(rows)
                    assert events==['S',(addr<<1,0),(tx,0),'Sr',(addr<<1|1,0),(expect,1),'P'],events
                    i2c_timing(rows,400)
                if proto=='jtag': jtag_check(rows,tx,ans,2,8,4,start)
                info.update(host_frames=frames,immediate_pages=immediate,settled_pages=pages,
                            peer_initial=init,target_config=cfg,tx=tx,expected=expect,
                            target_observed=[b.page(k) for k in (4,5,6)])
                b.words([0xa0000000])
            run_logged(c,f'system/{batch}/{proto}/{tx:02x}/{ans:02x}',xfer)
    b.words([0xa2000000]);c.last_status=None
