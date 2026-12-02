"""Complete byte-value coverage in each selected role. Each partner has its own value."""
from extra import run_logged
from peers import uart_source,uart_check,spi_check,i2c_decode,i2c_timing,jtag_check


def suite(c,num):
    from tools import programs as fw
    b=c.b
    for role in ['UART-TX-9600','UART-RX-9600','UART-TX-115200','UART-RX-115200']+[f'SPI-{m}' for m in range(4)]+[
            f'I2C-{op}-{khz}' for khz in (100,400) for op in ('W','R')]+['JTAG-DR8']:
        pieces=role.split('-');kind=pieces[0]
        if kind=='UART':
            op=pieces[1];baud=int(pieces[2]);per=round(50e6/baud)
            img=(fw.uart_rx if op=='RX' else fw.uart_tx)(baud)
        elif kind=='SPI':mode=int(pieces[-1]);img=fw.spi(mode)
        elif kind=='I2C':op=pieces[1];khz=int(pieces[-1]);img=(fw.i2c_read if op=='R' else fw.i2c_write)(0x52,khz)
        else:img=fw.jtag_scan()
        od=3 if kind=='I2C' else 0
        b.load(img,od)
        for i in range(256):
            tx=(i*157+39)&255;rx=tx^0xa5
            def run(info):
                idle=(0,0,15);cfg=0;script=[];result=0
                if kind=='UART' and op=='RX':
                    result=rx;idle=(2,2,15);script=uart_source(rx,per,16+(i*149)%480)
                if kind=='SPI':cfg=2|mode<<4|rx<<8;result=rx;idle=(0,0,8|mode>>1)
                if kind=='I2C':cfg=3|0xa5<<8|0x52<<16;result=rx if op=='R' else 0
                if kind=='JTAG':cfg=1|(i%16)<<4|rx<<8;idle=(0,0,0);result=rx
                b.peer(script,init=idle);b.words([0xa0000000|cfg]);s,r,f,rows=b.run(tx,wait=.0016)
                assert (s,r)==(0xa2,result),(role,tx,rx,s,r)
                if kind=='UART' and op=='TX':uart_check(rows,tx,per)
                if kind=='SPI':
                    spi_check(rows,mode,tx,rx);q=b.page(4)
                    assert (q>>16&255,q>>8&255,q&255)==(8,1,tx)
                if kind=='I2C':
                    exp=['S',(0xa4,0),(tx,0)]
                    if op=='R':exp+=['Sr',(0xa5,0),(rx,1)]
                    assert i2c_decode(rows)==exp+['P'];i2c_timing(rows,khz)
                if kind=='JTAG':
                    jtag_check(rows,tx,rx,2,8,4,i%16)
                    q=b.page(4);assert q&255==tx and q>>24&15==1
                info.update(role=role,tx=tx,independent_return=rx,expected=result,status=s,result=r,flags=f,
                            trace=[[rr.t,rr.raw] for rr in rows])
            previous=c.failed
            run_logged(c,f'all_bytes/{role}/{tx:02x}',run)
            if c.failed!=previous:b.load(img,od)
    b.words([0xa0000000]);c.last_status=None
