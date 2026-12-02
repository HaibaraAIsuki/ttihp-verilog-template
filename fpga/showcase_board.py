"""Load the published seven-window image once, then exercise all real FPGA endpoints."""
import hashlib,json,time
from link import ROOT
from extra import run_logged
from system_demo import bus
from v4c import crc
from peers import uart_source,spi_check,i2c_source,i2c_decode,i2c_timing,jtag_check,wait,drive,hold,TAP


def suite(c,num):
    from tools.onewire import crc8,validate_ds18b20
    b=c.b;rng=c.rng
    folder=ROOT/'programs/showcase'
    image=[int(x,16) for x in (folder/'showcase.hex').read_text().splitlines()]
    m=json.loads((folder/'windows.json').read_text());sig=hashlib.sha256(b''.join(w.to_bytes(2,'big') for w in image)).hexdigest()
    assert len(image)==253 and sig==m['sha256_msb_first_words'] and crc(image)==0xbedb
    def upload(info):
        b.words([0xa2000001])
        cmds=[(1,0)]+[(2,w) for w in image]+[(13,crc(image))]
        replies=[bus(b.link,cmds[i:i+42]) for i in range(0,len(cmds),42)]
        assert replies[-1]==[0,0xa0,0x82,0],replies
        info.update(words=len(image),sha256_msb_first_words=sig,crc=hex(crc(image)),
                    windows=m['windows'],upload_frames=len(cmds),direct_external_host_pages=replies)
        b.words([0xa2000000]);b.image=(tuple(image),None)
    run_logged(c,'showcase/one_actual_usb_image_upload',upload)
    for round_no in range(1+num):
      initial=round_no%16
      first=['uart','spi','jtag','onewire','idcode'];rng.shuffle(first)
      order=first+['i2c','clamp','clear','i2c']
      if round_no&1:order=order[-4:]+order[:-4]
      for k,name in enumerate(order):
        w=m['windows']['i2c' if name=='clamp' else name]
        tx=rng.randrange(256);rx=rng.randrange(256);ident=((rng.getrandbits(32)&~1)|1)
        n=1+round_no%9;source=[];idle=(0,0,15);cfg=[0xa0000000]
        if name=='uart':source=uart_source(rx,434,200);idle=(2,2,15)
        if name=='spi':idle=(0,0,9);cfg=[0xa0000032|rx<<8]
        if name=='i2c':cfg=[0xa0000003|rx<<8|0x52<<16]
        if name=='jtag':idle=(0,0,0);cfg=[0xa0000001|initial<<4|rx<<8]
        if name=='clamp':source=i2c_source(True,rx)[:-1]+[wait(2,2,oe=True),drive(2,0),0]
        if name=='clear':idle=(2,0,15);source=[wait(1,0),wait(1,1)]*(n-1)+[wait(1,0),hold(12),drive(0,0),0]
        if name=='idcode':idle=(0,0,0);cfg=[0xa0000008|initial<<4|(ident>>24)<<8,0xa1000000|(ident&0xffffff)]
        if name=='onewire':
            raw=bytes([0x28]+[rng.randrange(256) for _ in range(6)]);rom=raw+bytes([crc8(raw)]);x=int.from_bytes(rom,'little')
            cfg=[0xa0000005,0xa3000000|(x&0xffffff),0xa4000000|(x>>24&0xffffff),0xa5000000|(x>>48),
                 0xa6000000|1500,0xa7000000|4900,0xa8000000|120]
        def run(info):
            # Frame generation for WINDOW and CONFIG uses the separately clocked
            # PC. START uses the on-fabric host to arm the peer on the same event.
            b.words([0xa0000000,0xa2000001])
            pre=bus(b.link,[(11,0),(10,w['first']|w['last']<<8),(3,w['open_drain'])])
            assert pre==[0,0xa0,0x82,0],pre
            b.words([0xa2000000]);b.peer([],init=idle);b.peer(source,init=idle);b.words(cfg)
            b.begin(tx);time.sleep(.002);got=[]
            if name in ('onewire','idcode'):
                limit=time.monotonic()+.18
                while time.monotonic()<limit:
                    state=b.status()[0];q=b.page(7)
                    if q>>8&1:got.append(q&255);b.words([b.frame(9)])
                    elif state!=0xa1:break
            s,r,flags,rows=b.finish()
            assert s==(0xa4 if name=='clamp' else 0xa2),(name,s,r)
            # Independently read the four public UO pages through the PC.
            b.words([0xa2000001]);post=bus(b.link,[]);b.words([0xa2000000])
            assert post==[r,s,0x80 if name=='clamp' else 0x82,0],(name,post,r,s)
            if name=='spi':assert r==rx;spi_check(rows,3,tx,rx)
            if name=='uart':assert r==rx and all(not z.oe for z in rows)
            if name=='i2c':
                assert r==rx^tx
                assert i2c_decode(rows)==['S',(0xa4,0),(tx,0),'Sr',(0xa5,0),(r,1),'P'];i2c_timing(rows,400)
            if name=='clamp':assert not rows[-1].pins&2 and i2c_decode(rows)[-1]!=(0,0) and 'P' not in i2c_decode(rows)
            if name=='clear':
                edges=[rr for p,rr in zip(rows,rows[1:]) if not p.pins&1 and rr.pins&1]
                assert len(edges)==n+1 and edges[-1].oe&2
            if name=='jtag':assert r==rx;jtag_check(rows,tx,rx,2,8,4,initial)
            if name=='onewire':
                assert bytes(got)==rom;validate_ds18b20(got)
            if name=='idcode':
                assert len(got)==4 and int.from_bytes(bytes(got),'little')==ident
                assert b.page(5)==ident and b.page(4)>>24&15==1
            info.update(image_sha256=sig,window=w,round=round_no,protocol=name,position=k,
                        payload=tx,peer_answer=rx,peer_words=source,peer_initial=idle,fixture_config=cfg,
                        status=s,result=r,flags=flags,received_fifo=got,external_pages=post,
                        trace=[[z.t,z.raw] for z in rows])
            b.words([0xa0000000])
        prior=c.failed
        run_logged(c,f'showcase/round{round_no}/{k}/{name}',run)
        if c.failed!=prior: return  # failed callback resets the resident image
    c.last_status=None
