"""USB-clocked request/response bursts with one START and one final REQUEST."""
import async_link
from extra import run_logged,calibrate
from peers import bits


def suite(c,num):
    from tools.uart_service import image
    b=c.b;rng=c.rng
    clocks={d:calibrate(c,d) for d in (3,9)}
    for baud,div,per in ((115200,3,434),(9600,9,5208)):
      for n in range(2+num//4):
        def run(info):
            img=image(baud);b.load(img);b.peer([],init=(0,0,15))
            b.words([0xa0000004]);b.begin(0)
            requests=[]
            for i in range(18):
                k={3:'false_start',7:'bad_stop',9:'break',13:'bad_stop',15:'false_start'}.get(i,'valid')
                requests.append((k,rng.randrange(256)))
            replies=[];windows=[]
            chunk=2 if baud==9600 else 3
            for batch in range(0,len(requests),chunk):
                syms=[0,2,2]+[0x22]*14;pieces=[]
                for k,v in requests[batch:batch+chunk]:
                    sym=clocks[div];ratio=per/sym;first=len(syms)
                    if k=='false_start':
                        syms.extend([0x20]*max(1,round(.17*ratio)))
                    elif k=='break':
                        syms.extend([0x20]*round(21*ratio))
                    else:
                        levels=[0]+bits(v,8,False)+[int(k!='bad_stop')]
                        current=0.0
                        for lev in levels:
                            old=current;current+=ratio*(1+rng.choice([-.018,0,.019]))
                            syms.extend([0x20|lev<<1]*(round(current)-round(old)))
                    syms.extend([0x22]*round(15*ratio))
                    pieces.append((k,v,first,len(syms)))
                syms += [0x22]*8+[2]*4
                cap=async_link.send(b.link,syms,div)
                for k,v,lo,hi in pieces:
                    raw=[q&1 for q in cap[lo+2:hi+2]]
                    falls=[j for j in range(1,len(raw)) if raw[j-1] and not raw[j]]
                    if k=='valid':
                        assert falls,(k,v)
                        st=falls[0];slot=per/clocks[div]
                        obs=[raw[st+round((bit+.45)*slot)] for bit in range(10)]
                        assert obs==[0]+bits(v,8,False)+[1],(baud,v,obs)
                        assert all(raw[st+round(10*slot)+2:]),(baud,v,'second frame')
                        replies.append(v)
                    else:assert not falls and all(raw),(k,v,falls)
                    windows.append({'kind':k,'sent':v,'usb_samples':len(raw),'falling_edges':len(falls)})
            # The only ASIC host action after the initial START is this REQUEST.
            b.words([b.frame(12)]);s,r,f,rows=b.finish();b.words([0xa0000000])
            assert s==0xa2 and r==replies[-1] and all(z.oe&0xe==0 for z in rows)
            frames=[];border=-1
            for p,z in zip(rows,rows[1:]):
                if z.t<border or not(z.oe&1 and p.pins&1 and not z.pins&1):continue
                levels=[next(rr for rr in reversed(rows) if rr.t<=z.t+(i*per)+per//2).pins&1 for i in range(10)]
                assert levels[0]==0 and levels[-1]==1
                frames.append(sum(q<<i for i,q in enumerate(levels[1:9])));border=z.t+10*per
            assert frames==replies and len(frames)==13,(baud,frames,replies)
            info.update(baud=baud,source=img,status=s,result=r,flags=f,requests=windows,replies=frames,
                        independent_usb_replies=replies,host_commands_after_start=[12],intermediate_host_commands=0,
                        symbol_clocks=clocks[div],trace=[[rr.t,rr.raw] for rr in rows])
        run_logged(c,f'uart_service/{baud}/session{n}',run)
    c.last_status=None
