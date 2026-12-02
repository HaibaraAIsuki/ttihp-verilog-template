"""Independent USB-adapter stimulus. One eight-TCK USER2 symbol sets driver mask/value.
The capture register returns previously observed driver enables and resolved pins.
"""
import struct
import time
from peers import bits, byte


def send(link,symbols,divisor):
    assert 0<=divisor<=65535 and 1<=len(symbols)<=8192
    link.ir(3)
    link.send(b'\x86'+struct.pack('<H',divisor))
    link.tms(3,1)
    # The upstream Zynq DAP BYPASS contributes one serial register before
    # PL TDI. Advance the transmitted stream by one bit to align its bytes.
    # First symbol is an idle RELEASE (its dropped LSB is zero).
    assert symbols[0]&1==0, "first raw symbol must have bit 0 clear"
    symbols=list(symbols)+[0]*4
    align=bytes((x>>1)|((y&1)<<7) for x,y in zip(symbols,list(symbols[1:])+[0]))
    read=link.exchange(align)
    link.exit_scan(1)
    link.send(b'\x86\x1d\x00')   # restore 1 MHz for USER1
    link.ir(2)
    return read


def uart(data,baud,symbol_core_clocks,ppm=0,phase=0,glitch=False,bad_stop=False):
    # This adapter quantizes TCK rates. Use measured recorder timestamps.
    sample_rate=50e6/symbol_core_clocks
    slots=sample_rate/baud*(1+ppm*1e-6)
    out=[0,2,2]+[0x22]*(24+phase)
    if glitch:
        out+=[0x20]*max(1,int(slots*.17))+[0x22]*round(slots*2)
    for i,v in enumerate([0]+bits(data,8,False)+[int(not bad_stop)]):
        out += [0x20|(v<<1)] * (round(slots*(i+1))-round(slots*i))
    return out+[0x22]*16+[2]*3


def spi(mode,tx,half=3,short=0):
    idle,pha=mode>>1,mode&1
    def cmd(cs,clk,mosi): return 0xb0 | cs<<3 | clk | mosi<<1
    # Preload CS_n and CPOL as undriven data before enabling the peer.
    # Updating OE and a high data value together can generate a real runt on
    # the resolved fabric wire despite nominally identical idle levels.
    out=[0]*4+[cmd(1,idle,0)&15]*3+[cmd(1,idle,0)]*8
    start=len(out)
    out += [cmd(0,idle,0)]*half
    sample=[]
    for v in bits(tx,8,True)[:short or 8]:
        if pha:
            out += [cmd(0,1-idle,v)]*half
            sample.append(len(out)-1)
            out += [cmd(0,idle,v)]*half
        else:
            out += [cmd(0,idle,v)]*half
            sample.append(len(out)-1)
            out += [cmd(0,1-idle,v)]*half
    if not pha: out+=[cmd(0,idle,0)]*half
    out += [cmd(1,idle,0)]*12+[cmd(1,idle,0)&15]*3
    return out,sample


def i2c(addr,read,data,half=3):
    # Pin is driven LOW or released. All pulls are inside the FPGA fixture.
    def sym(scl,sda): return ((not scl) | ((not sda)<<1))<<4
    out=[sym(1,1)]*(half*2)
    out += [sym(1,0)]*half
    read_slots=[]
    prior=0
    def send(v):
        nonlocal prior
        out.extend([sym(0,prior)]+[sym(0,v)]*(half-1)+[sym(1,v)]*half)
        prior=v
    def recv():
        nonlocal prior
        out.extend([sym(0,prior)]+[sym(0,1)]*(half-1))
        prior=1
        read_slots.append(len(out)+1)
        out.extend([sym(1,1)]*half)
    for v in bits(addr<<1|int(read),8,True): send(v)
    recv()
    if read:
        for _ in range(8): recv()
        send(1) # controller NACK
    else:
        for v in bits(data,8,True): send(v)
        recv()
    # SDA changes one symbol after lowering SCL on the STOP setup path.
    out += [sym(0,1)]+[sym(0,0)]*half+[sym(1,0)]*half+[sym(1,1)]*(half*2)
    return out,read_slots
