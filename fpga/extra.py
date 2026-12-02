"""Board-only asynchronous, bounded error, queue ordering and reload exercises."""
import base64
import hashlib
import json
import time
import traceback
import async_link
from peers import bits,byte,i2c_decode,i2c_timing,spi_source,spi_check,i2c_source,jtag_source,jtag_check,uart_source


def run_logged(c, name, callback):
    info={'index':c.passed+c.failed,'name':name}
    try:
        callback(info)
        c.passed+=1; info['ok']=True
    except Exception as exc:
        c.failed+=1; info.update(ok=False,error=str(exc),stack=traceback.format_exc())
        c.last_status=None
        print('FAIL',name,repr(exc),flush=True)
        # Recovery includes all pins and unused target modes.
        try:
            c.b.words([0x10000000])
        except Exception: pass
    c.log.write(json.dumps(info,separators=(',',':'))+'\n')
    if (c.passed+c.failed)%100==0: print(c.passed,'pass',c.failed,'fail',flush=True)


def observed(info, b):
    s,r,f,rows=b.finish()
    info.update(status=s,result=r,flags=f,trace=[[row.t,row.raw] for row in rows])
    return s,r,rows


def calibrate(c,divisor):
    b=c.b
    b.load([0x9000]); b.peer([]); b.words([0xa0000004]); b.begin(0)
    # Toggle every eight TCK. Measure elapsed time across the settled portion.
    symbols=[0]*12+([0x10,0x11]*32)+[1]*4+[0]*4
    cap=async_link.send(b.link,symbols,divisor)
    _,_,_,rows=b.finish()
    interesting=[r for r in rows if r.peer==1]
    unique=[]
    for row in interesting:
        if not unique or unique[-1].pval!=row.pval: unique.append(row)
    assert len(unique)==64,(divisor,len(unique))
    cycles=(unique[-1].t-unique[0].t)/63
    assert 10 < cycles < 500,cycles
    assert all((cap[k+2]&1)==(symbols[k]&1) for k in range(12,76))
    return cycles


def async_suite(c,num):
    from experiments.v2.firmware import assemble, uart_rearm_source, spi_target_source, i2c_target_source
    from tools import programs as fw
    b=c.b; rng=c.rng
    clocks={d:calibrate(c,d) for d in (1,3,9)}
    print('Independent FTDI symbol periods in 50 MHz core cycles:',clocks,flush=True)
    def transfer(info,img,tx,symbols,div,init,od):
        info.update(image_words=img,tx=tx,od=od,peer_idle=init,divider=div,
                    symbol_cycles=clocks[div],waveform=base64.b64encode(bytes(symbols)).decode())
        b.load(img,od); b.peer([],init); b.words([0xa0000004]); b.begin(tx)
        cap=async_link.send(b.link,symbols,div)
        info['capture']=base64.b64encode(cap).decode()
        s,r,rows=observed(info,b)
        return s,r,rows,cap
    for i in range(16+num):
        baud=(9600,115200)[i%2]; div=(1,3,9)[i%3]; data=rng.randrange(256)
        ppm=(-20_000,0,20_000)[(i//2)%3]; glitch=bool(i%4<2); bad=i%8==7
        def one(info):
            syms=async_link.uart(data,baud,clocks[div],ppm,rng.randrange(16),glitch,bad)
            img=assemble(uart_rearm_source(baud))
            s,r,rows,_=transfer(info,img,0,syms,div,(0,0,15),0)
            assert (s,r)==((0xa4,0) if bad else (0xa2,data)),(s,r,data)
            assert all(row.oe==0 for row in rows)
        run_logged(c,f'usb_uart/rx/{baud}/div{div}/{data:02x}/ppm{ppm}/glitch{glitch}/stop{not bad}',one)
        def txcase(info):
            syms=[0,2,2]+[0x22]*16+[0x20]*(int(50e6/(clocks[div]*baud)*12)+20)+[0x22]*16+[2]*3
            img=assemble('arm:\nBRPIN 1, 1, arm\n'+fw.uart_tx_source(baud))
            s,r,rows,cap=transfer(info,img,data,syms,div,(0,0,15),0)
            assert (s,r)==(0xa2,0),(s,r)
            samples=[v&1 for v in cap]
            # The peer samples the TX pin while a separate lane starts the waveform.
            first=next(j for j in range(1,len(samples)) if samples[j-1] and not samples[j])
            length=50e6/(baud*clocks[div])
            frame=[samples[first+round((i+.45)*length)] for i in range(10)]
            assert frame==[0]+bits(data,8,False)+[1],(frame,data,first,length)
        run_logged(c,f'usb_uart/tx/{baud}/div{div}/{data:02x}',txcase)
    for mode in range(4):
        for i in range(6+num):
            div=(1,3,9)[i%3]; half=(2,3,4)[i%3]
            tx,rx=rng.randrange(256),rng.randrange(256)
            short=1+i%7 if i%4==3 else 0
            def one(info):
                symbols,positions=async_link.spi(mode,tx,half,short)
                img=assemble('arm:\nBRPIN 3,1,arm\n'+spi_target_source(mode))
                s,r,rows,cap=transfer(info,img,rx,symbols,div,(0,0,8|mode>>1),0)
                assert s==(0xa4 if short else 0xa2) and (short or r==tx),(s,r)
                assert all(not rr.oe&0xb for rr in rows)
                result=byte([(cap[k+2]>>2)&1 for k in positions],True)
                assert result==(rx>>(8-short) if short else rx),(result,rx,short)
            run_logged(c,f'usb_spi/mode{mode}/{tx:02x}/{rx:02x}/div{div}/half{half}/short{short}',one)
    for read in (False,True):
        for i in range(8+num):
            div=(1,3,9)[i%3]; half=(3,4,3)[i%3]
            addr=8+rng.randrange(112); rx=rng.randrange(256); tx=rng.randrange(256)
            # Two standard-class / fast-class cases alternate independently of
            # the core clock. At all settings each SCL phase fits the bounded WAIT.
            def one(info):
                syms,positions=async_link.i2c(addr,read,tx,half)
                img=assemble(i2c_target_source(addr,read))
                s,r,rows,cap=transfer(info,img,rx,syms,div,(0,0,15),3)
                assert s==0xa2 and r==(0 if read else tx),(s,r)
                events=i2c_decode(rows)
                expect=['S',(addr<<1|int(read),0),(rx if read else tx,int(read)),'P']
                assert events==expect,(events,expect)
                got=[(cap[k+2]>>1)&1 for k in positions]
                assert got==([0]+bits(rx,8,True) if read else [0,0]),got
                assert all(not r.oe&0xd for r in rows)
            run_logged(c,f'usb_i2c/{"r" if read else "w"}/{addr:02x}/{tx:02x}/{rx:02x}/div{div}/half{half}',one)
    b.words([0xa0000000]); c.last_status=None


def fifo_suite(c,num):
    from experiments.v2.firmware import assemble
    b=c.b; rng=c.rng
    def q():
        v=b.page(7)
        assert v>>16 == 0xf1f0,hex(v)
        st=(v>>8)&255
        tx_count,rx_count=(st>>4)&3,(st>>2)&3
        ready,valid=bool(st&2),bool(st&1)
        assert tx_count<=2 and rx_count<=2 and ready==(tx_count<2 and (c.rev==3 or b.status()[0]!=0xa4)) and valid==(rx_count>0)
        assert valid or (v&255)==0,hex(v)
        return tx_count,rx_count,v&255
    def loop_img(n,txget=0xf7ff,rxput=0xffff):
        # Unroll the eight bit positions so the outer loop can use COUNT.
        return [0x6000|n,txget]+([0x5004,0x1003,0x4004]*8)+[0x2100,rxput,0x7001,0]
    for i in range(12+num):
        n=3+rng.randrange(6); vals=[rng.randrange(256) for _ in range(n)]
        def one(info):
            img=loop_img(n)
            info.update(image_words=img,tx=vals,queue_observations=[])
            b.load(img); b.peer([])
            assert q()==(0,0,0)
            pre=(i%3)
            b.words([b.frame(8,v) for v in vals[:pre]])
            assert q()==(pre,0,0)
            b.begin(0)
            sent=pre; got=[]
            for step in range(4*n+10):
                txcnt,rxcnt,head=q()
                info['queue_observations'].append([txcnt,rxcnt,head])
                assert b.status()[0] in (0xa1,0xa2)
                if sent<n and txcnt<2 and (step<4 or not rxcnt or rng.randrange(3)):
                    burst=min(n-sent,2-txcnt,1+rng.randrange(2))
                    b.words([b.frame(8,v) for v in vals[sent:sent+burst]])
                    sent+=burst
                elif rxcnt:
                    got.append(head); assert got[-1]==vals[len(got)-1],(got,vals)
                    b.words([b.frame(9)])
                if len(got)==n: break
            s,r,rows=observed(info,b)
            assert (s,r)==(0xa2,vals[-1]) and got==vals and q()==(0,0,0),(s,r,got,vals)
            assert any(r.oe&1 for r in rows)
        run_logged(c,f'fifo/order/{i}/{bytes(vals).hex()}',one)
    for what in ('push_overflow','pop_empty','push_reserved','pop_reserved','tx_timeout','rx_timeout',
                 'rx_block_reset','tx_block_abort','rx_block_deselect','clear_while_waiting'):
        def one(info):
            img=loop_img(4,txget=0xf00f if what=='tx_timeout' else 0xf7ff,
                         rxput=0xf80f if what=='rx_timeout' else 0xffff)
            b.load(img); b.peer([])
            actions=[]
            if what.startswith('push') or what.startswith('pop'):
                actions=({'push_overflow':[(8,0x60),(8,0x61),(8,0x62)],'pop_empty':[(9,0)],
                          'push_reserved':[(8,0x101)],'pop_reserved':[(9,1)]})[what]
                b.words([b.frame(cmd,arg) for cmd,arg in actions])
                s,r=b.status(); assert s==0xa4,(s,r)
                info.update(status=s,result=r,queue=q(),host=actions)
            else:
                b.begin(0)
                if what.startswith('rx_'):
                    for x in range(4): b.words([b.frame(8,0x10+x)])
                if what=='rx_block_reset': b.words([0x10000000])
                if what=='tx_block_abort': b.words([b.frame(6)])
                if what=='rx_block_deselect': b.words([0x70000000,0x70000001])
                if what=='clear_while_waiting': b.words([b.frame(1)])
                s,r=b.status(); assert s==(0xa4 if what in ('tx_timeout','rx_timeout','tx_block_abort') else 0xa0),(s,r,q())
                if s==0xa0: assert q()==(0,0,0),q()
                info.update(status=s,result=r,queue=q())
            b.words([b.frame(1)])
            assert b.status()==(0xa0,0) and q()==(0,0,0)
        run_logged(c,f'fifo/{what}',one)
    c.last_status=None


def mixed_suite(c,num):
    from tools import programs as fw
    from experiments.v2.firmware import i2c_checked
    b=c.b; rng=c.rng
    def make(protocol):
        data=rng.randrange(256); peer=rng.randrange(256)
        if protocol==0:
            return fw.uart_rx(),uart_source(peer,434,rng.randrange(20,400)),0,(2,2,15),data,peer,None
        if protocol==1:
            m=rng.randrange(4)
            return fw.spi(m),spi_source(m,peer),0,(4,0,12|m>>1),data,peer,lambda r:spi_check(r,m,data,peer)
        if protocol==2:
            addr=rng.randrange(8,120)
            def verify(r):
                events=i2c_decode(r)
                assert events==['S',(addr<<1,0),(data,0),'Sr',(addr<<1|1,0),(peer,1),'P'],events
                i2c_timing(r,400)
            return i2c_checked(True,addr,400),i2c_source(True,peer),3,(0,0,15),data,peer,verify
        n=rng.randrange(1,9); ir=rng.randrange(16)
        return fw.jtag_scan(n,ir,4),jtag_source(peer,n,4),0,(8,0,0),data,(peer&((1<<n)-1))<<(8-n),lambda r:jtag_check(r,data,peer,ir,n)
    # Each directed pair is covered. Append randomized transitions for dwell.
    pairs=[(a,b) for a in range(4) for b in range(4) if a!=b]
    rng.shuffle(pairs)
    pairs += [tuple(rng.sample(range(4),2)) for _ in range(num)]
    for pair in pairs:
        for protocol in pair:
            img,script,od,init,data,want,decode=make(protocol)
            c.case(f'mixed/{pair[0]}to{pair[1]}/active{protocol}',img,script,od=od,init=init,
                   data=data,expected=want,decode=decode,force=True)
