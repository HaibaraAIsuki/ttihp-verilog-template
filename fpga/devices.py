"""Read-only digital device partners in the extended laboratory bitstream."""
from extra import run_logged
from fast_spi import edges,realized
from peers import byte,TAP
import time


def suite(c,num):
    from tools.spi_burst import jedec_source
    from tools.assembler import assemble
    from tools.jtag_idcode import idcode_image
    b=c.b;rng=c.rng
    for half in (2,3,4,5,6,10,25):
     for lag in range(4):
      for cmd in (0x9f,0,0x05):
       for ident in (0xef4018,0x55aa81,rng.randrange(1<<24)):
        def run(info):
            img=assemble(jedec_source(half).replace('TXIMM 0x9f',f'TXIMM {cmd}'))
            b.load(img);b.peer([],init=(0,0,8));b.words([0xa0000007|(lag<<4),0xa1000000|ident])
            s,r,f,rows=b.run(0);x,smp=edges(rows,0)
            returned=[]
            for _ in range(2):
                q=b.page(7);assert q>>8&1
                returned.append(q&255);b.words([b.frame(9)])
            returned.append(r)
            p0,p1,p2=[b.page(j) for j in (4,5,6)]
            b.words([0xa0000000])
            assert p0>>24==0xa7,(hex(p0),'extended lab image required')
            assert ((p0>>16)&255,(p0>>8)&255,p0&255)==(1,32,cmd),(hex(p0),cmd)
            assert (p1>>1&1)==int(cmd==0x9f) and p2==ident,(hex(p1),hex(p2))
            assert len(x)==64 and len(smp)==32
            command=[byte([(v.pins>>1)&1 for v in smp[j:j+8]],True) for j in range(0,32,8)]
            assert command==[cmd,0,0,0]
            for j in range(4):
                part=x[16*j:16*j+16]
                assert all(zz.t-yy.t==half for yy,zz in zip(part,part[1:]))
            captured=realized(rows,[z.t for z in smp],False)
            expected=bytes(byte(captured[j:j+8],True) for j in (8,16,24))
            assert s==0xa2 and bytes(returned)==expected,(hex(s),returned,expected)
            if cmd==0x9f and half>=lag+2:assert bytes(returned)==ident.to_bytes(3,'big'),(half,lag,returned,hex(ident))
            if cmd!=0x9f:assert all(not rr.peer&4 for rr in rows) and returned==[0,0,0]
            info.update(firmware_words=img,half_period_clocks=half,response_delay_registers=lag,
                        matched_command=cmd==0x9f,command=cmd,identity=ident,returned=bytes(returned).hex(),
                        matched_identity=cmd==0x9f and int.from_bytes(bytes(returned),'big')==ident,
                        predicted_from_signal=expected.hex(),target_reports=[p0,p1,p2],
                        interbyte_half_gaps=[x[j*16].t-x[j*16-1].t for j in range(1,4)],
                        status=s,flags=f,trace=[[y.t,y.raw] for y in rows])
        run_logged(c,f'nor/h{half}/lag{lag}/cmd{cmd:02x}/id{ident:06x}',run)
    for initial in range(16):
      for ident in (0x13722093,0x4ba00477,(rng.getrandbits(32)&~1)|1):
        def run(info):
            img=idcode_image();b.load(img);b.peer([],init=(0,0,0))
            b.words([0xa0000008 | initial<<4 | (ident>>24)<<8,0xa1000000|(ident&0xffffff)])
            b.begin(0);time.sleep(.002)
            q=b.page(7);pre_status=b.status()[0]
            assert pre_status==0xa1 and ((q>>10)&3)==2,(hex(q),hex(pre_status))
            returned=[];visits=[]
            for _ in range(16):
                state=b.status()[0];q=b.page(7);visits.append(q)
                if q>>8&1:returned.append(q&255);b.words([b.frame(9)])
                elif state==0xa2:break
            s,r,flags,rows=b.finish();p0,p1,p2=[b.page(j) for j in (4,5,6)]
            b.words([0xa0000000])
            assert (p0>>28,p0>>24&15,p0>>16&255,p0>>8&255,p0&255,p1,p2)==(10,1,32,1,1,ident,0),(hex(p0),hex(p1),hex(p2))
            assert s==0xa2 and int.from_bytes(bytes(returned),'little')==ident and len(returned)==4,(hex(s),returned,hex(ident))
            st=initial;ons=[];tms=[];tdo=[];tdi=[];times=[]
            for p,y in zip(rows,rows[1:]):
                if y.oe&1 and y.pins&1 and not p.pins&1:
                    m=(y.pins>>1)&1; tms.append(m)
                    if st==4:tdo.append(y.pins>>3&1);tdi.append(y.pins>>2&1);times.append(y.t)
                    st=TAP[st][m];ons.append(st)
            assert st==1 and tms[:5]==[1]*5 and ons[4]==0
            assert sum(v<<i for i,v in enumerate(tdo[-32:]))==ident and not any(tdi[-32:])
            gaps=[b0-a for a,b0 in zip(times[-32:],times[-31:])]
            assert max(gaps)>1000,(max(gaps),gaps)
            info.update(firmware_words=img,initial_tap=initial,identity=hex(ident),fifo=returned,
                        queue_visits=visits,status=s,flags=flags,target_reports=[p0,p1,p2],
                        longest_rise_gap=max(gaps),trace=[[y.t,y.raw] for y in rows])
        run_logged(c,f'idcode/tap{initial}/{ident:08x}',run)
    c.last_status=None
