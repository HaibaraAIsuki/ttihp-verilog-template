"""Observe autonomous byte movement and its rejection on the preceding revision."""
from extra import run_logged
from peers import bits,drive,hold,uart_source,i2c_source,i2c_decode,i2c_timing


def uart_frame(rows,lane,period):
    mask=1<<lane
    edges=[r.t for p,r in zip(rows,rows[1:]) if p.pins&mask and not r.pins&mask and r.oe&mask]
    if not edges:return None
    start=edges[0]
    def sample(t):return int(bool(next(r for r in reversed(rows) if r.t<=t).pins&mask))
    frame=[sample(start+period*i+period//2) for i in range(10)]
    assert frame[0]==0 and frame[9]==1,frame
    rel=[r.t for p,r in zip(rows,rows[1:]) if p.oe&mask and not r.oe&mask and r.t>=start]
    assert rel==[start+period*10],(lane,period,start,rel)
    actual=[(r.t-start,sample(r.t)) for p,r in zip(rows,rows[1:]) if (p.pins^r.pins)&mask and start<=r.t<rel[0]]
    expected=[(i*period,v) for i,v in enumerate(frame) if i==0 or v!=frame[i-1]]
    assert actual==expected,(actual,expected)
    return sum(v<<i for i,v in enumerate(frame[1:9])),start,rel[0]


def suite(c,num,implemented):
    from experiments.forward.firmware import assemble_forward,echo_source,sensor_source
    b=c.b;rng=c.rng
    for baud,per in ((9600,5208),(115200,434)):
      img=assemble_forward(echo_source(baud))
      for i in range(22+num):
        val=[0,255,0x55,0xaa,0x80,1,0x81,0x7e][i%8] if i<8 else rng.randrange(256)
        tx=val^0xa5;typ=('valid','jitter','valid','bad_stop','glitch','absent')[i%6]
        def run(info):
            delta=round(per*.02)*(1 if i%2 else -1);phase=rng.randint(18,470)
            if typ=='absent':prog=[0]
            elif typ=='glitch':prog=uart_source(val,per,phase,glitch=12)
            else:
                levels=[0]+bits(val,8,False)+[int(typ!='bad_stop')]
                prog=[hold(phase)]
                for v in levels:
                    width=per+delta+(rng.randint(-per//70,per//70) if typ=='jitter' else 0)
                    prog+=[drive(2,v<<1),hold(width-1)]
                prog += [drive(2,2),0]
            b.load(img);b.peer(prog,init=(2,2,15));s,r,f,rows=b.run(tx)
            record=uart_frame(rows,0,per)
            ok=implemented and typ in ('valid','jitter')
            assert s==(0xa2 if ok else 0xa4),(baud,val,typ,s)
            if ok:assert record is not None and (record[0],r)==(val,val),(record,r,val)
            else:assert record is None,(typ,record)
            assert all(not rr.oe&14 for rr in rows)
            info.update(variant='supports TXFROMRX' if implemented else 'reserved A101',host_payload=tx,
                        input_byte=val,kind=typ,baud=baud,phase=phase,tx_frame=record,firmware_words=img,
                        peer_words=prog,status=s,result=r,flags=f,trace=[[rr.t,rr.raw] for rr in rows])
        run_logged(c,f'autonomous_uart/{baud}/{typ}/{val:02x}/i{i}',run)
    for khz in (100,400):
      for baud,per in ((9600,5208),(115200,434)):
       img=assemble_forward(sensor_source(khz,baud))
       for i in range(12+num):
        tx=rng.randrange(256);ans=rng.choice([0x55,0xaa,0xa5,0xff,1]);kind=('good','nack1','good','nack2','nack3','stuck_stop')[i%6]
        def run(info):
            want=tx^ans;cfg=0xa0000003|ans<<8|0x52<<16;option=0;prog=[]
            if kind.startswith('nack'):option=int(kind[-1])
            if kind=='stuck_stop':
                from peers import wait
                cfg=0xa0000000;prog=i2c_source(True,want)[:-1]+[wait(2,2,oe=True),drive(2,0),0]
            b.load(img,3);b.peer(prog,init=(0,0,15));b.words([cfg,0xa1000000|option]);s,r,f,rows=b.run(tx)
            b.words([0xa0000000])
            ok=implemented and kind=='good';record=uart_frame(rows,2,per);event=i2c_decode(rows)
            assert s==(0xa2 if ok else 0xa4)
            if kind!='stuck_stop':assert event[-1]=='P',event
            if kind=='good':
                assert event==['S',(0xa4,0),(tx,0),'Sr',(0xa5,0),(want,1),'P'],event
                i2c_timing(rows,khz)
            if ok:
                assert record is not None and record[0]==want and r==want and r!=tx,(record,want,r,tx)
                stop=next(rr.t for p,rr in zip(rows,rows[1:]) if (p.pins&3,rr.pins&3)==(1,3))
                assert record[1]-stop>=(235 if khz==100 else 65)
            else:assert record is None,(kind,record)
            info.update(variant='supports TXFROMRX' if implemented else 'reserved A101',host_register=tx,
                        target_seed=ans,expected_sensor=want,kind=kind,baud=baud,i2c_khz=khz,
                        tx_frame=record,decoded_i2c=event,firmware_words=img,peer_words=prog,
                        status=s,result=r,flags=f,trace=[[rr.t,rr.raw] for rr in rows])
        run_logged(c,f'autonomous_sensor/{khz}/{baud}/{kind}/{tx:02x}/i{i}',run)
    c.last_status=None
