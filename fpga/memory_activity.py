"""Observe actual portable RAM control at its clock edge, on instrumented FPGA builds."""
from extra import run_logged
from peers import uart_source,uart_check,spi_source,spi_check,i2c_source,i2c_decode,i2c_timing,jtag_source,jtag_check,hold,drive


def suite(c,num,reduced):
    from tools import programs as fw
    b=c.b;rowspec=[]
    for baud,per in ((9600,5208),(115200,434)):
        rowspec.extend([(f'UART-TX-{baud}',fw.uart_tx(baud),0,[],(0,0,15),0xa2,0,
                         lambda rows,p=per:uart_check(rows,0xa5,p),(0,0)),
                        (f'UART-RX-{baud}',fw.uart_rx(baud),0,uart_source(0x69,per,300),(2,2,15),0xa2,0x69,None,(0,0))])
    for mode in range(4):
        rowspec.append((f'SPI-{mode}',fw.spi(mode),0,spi_source(mode,0x69),(4,0,8|(mode>>1)),0xa2,0x69,
                        lambda rows,m=mode:spi_check(rows,m,0xa5,0x69),(0,0)))
    for khz in (100,400):
      for stretch in (0,400):
        def decode(rows,k=khz):
            assert i2c_decode(rows)==['S',(0xa4,0),(0xa5,0),'Sr',(0xa5,0),(0x69,1),'P'];i2c_timing(rows,k)
        rowspec.append((f'I2C-{khz}-stretch{stretch}',fw.i2c_read(0x52,khz),3,
                        i2c_source(True,0x69,stretch=stretch),(0,0,15),0xa2,0x69,decode,(0,0)))
    for n in (1,4,8):
        rowspec.append((f'JTAG-{n}',fw.jtag_scan(n),0,jtag_source(0x69,n),(8,0,0),0xa2,(0x69&((1<<n)-1))<<(8-n),
                        lambda rows,n=n:jtag_check(rows,0xa5,0x69,2,n),(0,0)))
    rowspec.extend([('END',[0],0,[],(0,0,15),0xa2,0,None,(0,0)),
                    ('DELAY4095',[0x1fff,0],0,[],(0,0,15),0xa2,0,None,(0,0)),
                    ('JUMP-self-ABORT',[0x9000],0,[],(0,0,15),0xa4,0,None,(3,1023)),
                    ('TXGET-blocked-ABORT',[0xf7ff,0],0,[],(0,0,15),0xa4,0,None,(3,1023)),
                    ('WAIT-490',[0x33ff,0],0,[hold(490),drive(1,1),0],(1,0,0),0xa2,0,None,(0,0))])
    def counters():return [b.page(k) for k in (13,14,15)]
    for name,img,od,script,init,st,val,decode,dist in rowspec:
        def run(info):
            pre=counters();b.load(img,od);post=counters()
            assert (post[0]-pre[0],post[1]-pre[1],post[2]-pre[2])==(0,len(img),0),('probe or image',pre,post)
            b.peer(script,init);s,r,f,rows=b.run(0xa5,dist)
            end=counters();reads,writes,active=[b0-a0 for a0,b0 in zip(post,end)]
            assert (s,r)==(st,val),(s,r)
            if decode:decode(rows)
            assert active>0 and writes==0 and 0<reads<=active+1,(reads,writes,active)
            if not reduced:assert reads==active+1,(reads,active)
            if reduced and name in ('JUMP-self-ABORT','TXGET-blocked-ABORT','WAIT-490','DELAY4095'):
                assert reads<=4,(name,reads,active)
            if reduced and name.startswith('UART'):assert reads<active/20,(name,reads,active)
            io=[]
            for row in rows:
                # Preserve every externally visible protocol transition, value
                # driven on an owned lane, and value/enable on the partner.
                sample=(row.oe,row.val&row.oe,row.pins,row.peer,row.pval&row.peer)
                if not io or io[-1][1:]!=list(sample):io.append([row.t,*sample])
            info.update(case=name,firmware_words=img,load_writes=len(img),reads=reads,run_writes=writes,
                        active_edges=active,control_snapshots=[pre,post,end],external_waveform=io,
                        status=s,result=r,flags=f,trace=[[v.t,v.raw] for v in rows])
        run_logged(c,f'memory_events/{name}',run)
    c.last_status=None
