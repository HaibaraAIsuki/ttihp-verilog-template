"""Actual board SCLK/return aperture across one-byte and JEDEC ID programs."""
from extra import run_logged
from peers import bits,byte,drive,hold


def edges(rows,mode):
    idle=mode>>1; selected=[r for r in rows if not r.pins&8]
    assert selected and selected[0].pins&1==idle
    x=[r for p,r in zip(rows,rows[1:]) if not r.pins&8 and (p.pins^r.pins)&1]
    cap=[r for r in x if r.pins&1==(idle if mode&1 else 1-idle)]
    return x,cap


def realized(rows,times,filtered):
    """Derive the input at SAMPLE from the separately recorded physical MISO."""
    data={r.t:r.pins>>2&1 for r in rows}
    samples={t-2:i for i,t in enumerate(times)};got=[None]*len(times)
    prev=stable=level=data[0];n=4
    for t in range(times[-1]+1):
        if t in data:level=data[t]
        if level!=prev:prev=level;n=1
        else:n=min(4,n+1)
        if n==4:stable=level
        if t in samples:got[samples[t]]=stable if filtered else level
    return got


def scheduled(values,times,offset):
    code=[];cycle=offset;state=0
    for value,t in zip(values,times):
        if value==state:continue
        assert t>=cycle,(cycle,t,value)
        if t>cycle:code.append(hold(t-cycle))
        code.append(drive(4,value<<2));cycle=t+1;state=value
    return code+[0]


def suite(c,num):
    from tools.spi_burst import byte_source,jedec_source
    from tools.assembler import assemble
    b=c.b
    for mode in range(4):
      for half in (2,3,4,5,10,25):
        img=assemble(byte_source(mode,half));idle=(0,0,8|mode>>1)
        b.load(img);b.peer([hold(20),drive(4,4),0],init=idle);s,r,f,ref=b.run(0)
        x,smp=edges(ref,mode);rise=[v.t for v in smp]
        offset=next(r.t for p,r in zip(ref,ref[1:]) if not p.pins&4 and r.pins&4)-20
        for filt in (False,True):
          for which in ('reactive','scheduled'):
           for val in (0x55,0xaa,0x81,0xff):
            def run(info):
                tx=val^0x5a
                b.load(img,0x40 if filt else 0)
                prog=[]
                if which=='reactive':
                    b.peer([],init=idle);b.words([0xa0000002|mode<<4|val<<8])
                else:
                    # Present valid MISO two clocks before capture (bypassed)
                    # and five when filtered. At a 2-clock half this uses
                    # advance knowledge; only the reactive peer tests response.
                    need=5 if filt else 2
                    prog=scheduled(bits(val,8,True),[v-need for v in rise],offset)
                    b.peer(prog,init=(4,0,idle[2]))
                s,r,f,rows=b.run(tx);x,smp=edges(rows,mode);t=[v.t for v in smp]
                if which=='reactive':
                    q=b.page(4);b.words([0xa0000000])
                    assert (q>>16&255,q>>8&255,q&255)==(8,1,tx),(tx,hex(q))
                assert t==rise and len(x)==16 and len(t)==8
                assert all(rv.t-pv.t==half for pv,rv in zip(x,x[1:]))
                assert byte([(v.pins>>1)&1 for v in smp],True)==tx
                actual=byte(realized(rows,t,filt),True)
                info.update(example='byte',clock_half_ticks=half,mode=mode,filtered=filt,source=which,
                            payload=tx,partner_byte=val,returned=r,matches_partner=r==val,
                            raw_expected=actual,scenario_words=img,peer_words=prog,
                            setup_requested=(5 if filt else 2) if which=='scheduled' else None,
                            sclk_edges=[v.t for v in x],flags=f,trace=[[v.t,v.raw] for v in rows])
                assert s==0xa2 and r==actual,(half,mode,filt,r,actual)
                if which=='scheduled':assert r==val,(half,mode,filt,r,val)
                if which=='reactive' and half>=(6 if filt else 3):assert r==val,(half,mode,filt,r,val)
            run_logged(c,f'fast_spi/{mode}/h{half}/filter{int(filt)}/{which}/{val:02x}',run)
    for half in (2,3,4,5,10,25):
      img=assemble(jedec_source(half));b.load(img);b.peer([hold(20),drive(4,4),0],init=(0,0,8))
      s,r,f,ref=b.run(0);x,smp=edges(ref,0);rise=[v.t for v in smp]
      offset=next(r.t for p,r in zip(ref,ref[1:]) if not p.pins&4 and r.pins&4)-20
      assert len(rise)==32
      for code in (0xef4018,0xc22017,0,0xffffff,0x55aa81):
        def read(info):
            tx=[0]+list(code.to_bytes(3,'big'));values=[v for n in tx for v in bits(n,8,True)]
            program=scheduled(values,[v-2 for v in rise],offset)
            b.load(img);b.peer(program,init=(4,0,8));s,r,f,rows=b.run(0)
            x,smp=edges(rows,0);assert [v.t for v in smp]==rise
            selected=[v for v in rows if not v.pins&8];assert selected
            txwire=[byte([(v.pins>>1)&1 for v in smp[i:i+8]],True) for i in range(0,32,8)]
            assert txwire==[0x9f,0,0,0],txwire
            for j in range(4):
                part=x[j*16:j*16+16];assert all(rr.t-p.t==half for p,rr in zip(part,part[1:]))
            fifo=[]
            for i in range(2):
                q=b.page(7);assert (q>>8&1)==1
                fifo.append(q&255);b.words([b.frame(9)])
            assert not (b.page(7)>>8&1)
            got=int.from_bytes(bytes(fifo+[r]),'big')
            info.update(example='JEDEC 0x9F',target='prearranged return bits',requested_id=code,
                        got=got,half_period_clocks=half,command_and_dummy=txwire,
                        interbyte_transition_gaps=[x[k*16].t-x[k*16-1].t for k in range(1,4)],
                        chip_select_low_span=selected[-1].t-selected[0].t,
                        fifo_bytes=fifo,result=r,scenario_words=img,peer_words=program,
                        status=s,trace=[[v.t,v.raw] for v in rows])
            assert s==0xa2 and got==code,(s,hex(got),hex(code))
        run_logged(c,f'fast_jedec/script/h{half}/{code:06x}',read)
    c.last_status=None
