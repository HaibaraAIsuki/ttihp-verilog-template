"""Validate the 1-Wire program against a separate synthesized ROM peripheral."""
import time
from extra import run_logged
from peers import bits,byte


def suite(c,num):
    from tools.onewire import crc8,read_rom_image,validate_ds18b20
    b=c.b; rng=c.rng
    for i in range(10+num):
        prefix=bytes([0x28]+[rng.randrange(256) for _ in range(6)])
        valid=prefix+bytes([crc8(prefix)])
        damaged=i%8==7
        rom=valid[:-1]+bytes([valid[-1]^1]) if damaged else valid
        value=int.from_bytes(rom,'little')
        pdelay=(800,1500,2800)[i%3]   # 16, 30, 56 us
        plen=(3000,4900,11000)[i%3]  # 60, 98, 220 us
        onset=(20,120,620)[i%3]
        def run(info):
            img=read_rom_image()
            b.load(img,1); b.peer([],init=(0,0,15))
            b.words([0xa0000005,0xa3000000|(value&0xffffff),0xa4000000|(value>>24&0xffffff),
                     0xa5000000|(value>>48),0xa6000000|pdelay,0xa7000000|plen,0xa8000000|onset])
            b.begin(0)
            # Intentionally leave the FIFO full for a while on selected cases.
            if i%2==1: time.sleep(.004)
            got=[]
            limit=time.monotonic()+.15
            while time.monotonic()<limit:
                status=b.status()[0]
                assert status in (0xa1,0xa2),('status',status,b.page(12))
                fifo=b.page(7)
                if fifo>>8&1:
                    got.append(fifo&255); b.words([b.frame(9)])
                elif status==0xa2: break
            s,r,flags,rows=b.finish()
            info.update(image_words=img,rom=rom.hex(),returned=bytes(got).hex(),
                        response_delay=onset,presence=[pdelay,plen],status=s,result=r,
                        flags=flags,target_state=hex(b.page(12)),trace=[[r.t,r.raw] for r in rows])
            assert s==0xa2 and bytes(got)==rom,(hex(s),got,rom)
            if damaged:
                try: validate_ds18b20(got)
                except ValueError: pass
                else: raise AssertionError('damaged CRC accepted')
            else: assert validate_ds18b20(got)==rom
            device=b.page(12)
            assert (device>>24,device>>16&127,device>>8&255)==(0x19,64,0x33),hex(device)
            assert all(not(r.oe & r.val) and not r.oe&14 for r in rows)
            falls=[r.t for p,r in zip(rows,rows[1:]) if not p.oe&1 and r.oe&1]
            releases=[r.t for p,r in zip(rows,rows[1:]) if p.oe&1 and not r.oe&1]
            lows=[d-u for u,d in zip(falls,releases)]
            assert len(lows)==73 and 24000<=lows[0]<=48000,(len(lows),lows[:12])
            assert lows[1:9]==[300 if bit else 3150 for bit in bits(0x33,8,False)],lows[1:9]
            assert all(low==100 for low in lows[9:]),lows[9:]
            assert falls[1]-releases[0]>=24000
            for j in range(2,len(falls)):
                assert falls[j]-releases[j-1]>=50
                period=falls[j]-falls[j-1]
                # Bytes may be separated by a longer high interval while host stalls.
                assert period>=3000 and (period<=6000 or (j>=17 and (j-9)%8==0)),(j,period)
            b.words([0xa0000000])
        run_logged(c,f'onewire/{i}/{rom.hex()}/crc{"bad" if damaged else "good"}',run)
    for what,init,script in [('absent',(0,0,15),[0]),('stuck_low',(1,0,15),[0])]:
        b.words([0xa0000000])
        c.case('onewire/'+what,read_rom_image(),script,od=1,init=init,status=0xa4,expected=None)
    c.last_status=None
