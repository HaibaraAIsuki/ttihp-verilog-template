"""Pin-level tests of the actual ASIC host front end and its frame boundaries."""
import base64
from extra import run_logged
import async_link
from peers import bits


def suite(c,num):
    b=c.b; rng=c.rng
    def wire(cmd,arg=0,n=24,res=0):
        raw=res<<20|cmd<<16|arg; seq=[]
        seq+=[0x81]*4
        seq+=[0x80]*2
        for v in bits(raw,24,True)[:n]:
            seq += [0x80|v<<2,0x82|v<<2,0x80|v<<2]
        for _ in range(max(0,n-24)): seq += [0x80,0x82,0x80]
        seq += [0x81]*4
        return seq
    for i in range(10+num):
        val=rng.randrange(256); div=(1,3,9)[i%3]
        # Eight SAMPLEs from a pre-loaded fixture byte require distinct
        # levels, so build the return value by unrolling DRIVE/DELAY/SAMPLE.
        img=[]
        for bit in bits(val,8,True):
            img += [0x2101|(bit<<4),0x1003,0x4004]
        img+=[0]
        def one(info):
            b.peer([]); b.words([0xa0000000,0xa2000001])
            seq=[0]*4+wire(1)+wire(3,0)
            for w in img: seq+=wire(2,w)
            seq+=wire(5,len(img))
            # Host requests the status and result outputs directly; do not
            # infer success only from the fixture's cached status.
            seq += [0x89]*14; status_pos=len(seq)-3
            seq += [0x81]*14; result_pos=len(seq)-3
            caps=async_link.send(b.link,seq,div)
            assert caps[status_pos+2]==0xa2 and caps[result_pos+2]==val,(caps[status_pos+2],caps[result_pos+2],val)
            b.words([0xa2000000]); cached=[b.status(),b.status()]
            info.update(qualified_capture=list(caps[-36:]),cached=cached,divider=div,tx=val,image_words=img,transmitted_symbols=len(seq),
                        external_status=caps[status_pos+2],external_result=caps[result_pos+2])
            assert all(st==(0xa2,val) for st in cached),(cached,hex(val))
        run_logged(c,f'host/usb_program/{val:02x}/div{div}',one)
    for n in (0,1,7,16,23,25,31):
        def malformed(info):
            b.words([0xa0000000,0xa2000001])
            seq=[0]*4+wire(1)+wire(2,0x0000,n)+[0x89]*12
            cap=async_link.send(b.link,seq,3); assert cap[len(seq)-1]==0xa4,cap[-12:].hex()
            b.words([0xa2000000]); assert b.status()[0]==0xa4
            info.update(bits=n,external_status=cap[len(seq)-1])
        run_logged(c,f'host/usb_frame_length/{n}',malformed)
    for half in (4,5,7,8,15):
        def fast(info):
            b.words([0x50000018|half<<8])
            b.load([0x2111,0x101f,0x4004,0]); b.peer([])
            s,r,_,rows=b.run(0)
            assert (s,r)==(0xa2,1),(s,r)
            info.update(half_period=half,status=s,result=r,trace=[[rr.t,rr.raw] for rr in rows])
            b.words([0x50000018])
        run_logged(c,f'host/internal_half_period/{half}',fast)
    b.words([0x10000000]); c.last_status=None
