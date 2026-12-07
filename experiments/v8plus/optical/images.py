"""Compile digital carrier and Manchester primitives, leaving TX bits to target code."""
from pathlib import Path
import sys, binascii
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
sys.path.insert(0,str(ROOT))
from tools.programs import delays
from tools.assembler import assemble, encode_v6

class Image:
    def __init__(self):
        self.lines=[]
        self.serial=0
    def emit(self,*text):
        self.lines.extend(text)
    def delay(self,n):
        # Compact synchronous delay. This macro consumes the one PPE counter.
        while n>8192:
            count=min(255,n//4096)
            if n-count*4096<1:count-=1
            label='pause'+str(self.serial)
            self.serial+=1
            self.emit(f'COUNT {count}',label+':','DELAY 4095','LOOP '+label)
            n-=1+count*4096
        self.emit(delays(n))
    def carrier(self,n,p):
        while n:
            m=min(n,255)
            n-=m
            label='mark'+str(self.serial)
            self.serial+=1
            h=p//3
            self.emit(f'COUNT {m}',label+':','DRIVE 1,1,1',f'DELAY {h-1}',
                      'DRIVE 1,0,1',f'DELAY {p-h-2}','LOOP '+label)
    def wait(self,level):
        label='edge'+str(self.serial)
        self.serial+=1
        self.emit(label+':',f'BRPIN 1,{1-level},'+label)
    def source(self):
        return '\n'.join(self.lines)+'\n'


def manchester_rx(m,half,groups,active):
    # Align to the first visible transition. First RC-5 half is idle.
    if active:m.wait(1)
    m.emit(delays(half//2))
    for n in groups:
        label='samples'+str(m.serial)
        m.serial+=1
        m.emit(f'COUNT {n}',label+':','SAMPLE 1,MSB','CALL delay_half','LOOP '+label,'RXPUT 1')


def source(role):
    m=Image()
    m.emit('DRIVE 1,1,1' if role==20 else 'DRIVE 1,0,1','DELAY 50')
    if role==27:
        m.carrier(342,1316)
        m.delay(225000)
        m.emit(*(['CALL zero']*32),'DELAY 1')
        m.carrier(21,1316)
        # 110 ms start-to-start. Complemented bytes fix the number of long symbols.
        m.delay(5500000-342*1316-1-225000-2700000-21*1316-2)
        m.carrier(342,1316)
        m.delay(112500)
        m.carrier(21,1316)
        m.emit('DRIVE 1,0,0')
        m.wait(1)
        m.delay(410000)
        m.emit('EXPECT 1,1')
        m.wait(0)
        m.delay(192000)
        m.emit('EXPECT 1,0')
        m.wait(1)
        for _ in range(4):
            m.emit('COUNT 8','group'+str(_)+':','CALL bit','LOOP group'+str(_),'RXPUT 1')
        m.wait(0)
        m.wait(1)
        m.delay(410000)
        m.emit('EXPECT 1,1')
        m.wait(0)
        m.delay(93000)
        m.emit('EXPECT 1,0')
        m.delay(32000)
        m.emit('EXPECT 1,1')
        m.delay(30000)
        m.emit('EXPECT 1,0','END','bit:')
        # Measure space from the falling edge. A short space is already in
        # the following mark at 815 us. A long space is still idle.
        m.wait(0)
        m.emit(delays(19000),'EXPECT 1,0',delays(21750),'SAMPLE 1,LSB')
        m.wait(1)
        m.emit('RET')
        for tag,total in [('zero',56250),('one',112500)]:
            m.emit(tag+':')
            m.carrier(21,1316)
            m.delay(total-21*1316-3)
            m.emit('RET')
    elif role==28:
        h=44448
        for i in range(2):
            m.emit(*(['CALL zero']*28))
            if i==0:m.delay(5700000-28*(h+3))
        m.emit('DRIVE 1,0,0')
        for _ in range(2):manchester_rx(m,h,[8,8,8,3],True)
        m.emit('END','zero:')
        m.delay(h+1)
        m.emit('RET','one:')
        m.carrier(32,1389)
        m.emit('RET','delay_half:',delays(h-4),'RET')
    else:
        h=20833
        m.emit(*(['CALL zero']*17),'DELAY 1','DRIVE 1,1,1')
        m.delay(h*4-1)
        m.emit('DRIVE 1,1,0')
        m.emit('COUNT 150','early:','EXPECT 1,1','DELAY 960','LOOP early',
               'COUNT 226','poll:','BRPIN 1,0,response','DELAY 1397','LOOP poll',
               'END','response:')
        manchester_rx(m,h,[8,8,2],False)
        for _ in range(4):m.emit('EXPECT 1,1','CALL delay_half')
        m.emit('END','delay_half:',delays(h-4),'RET')
        for level,tag in enumerate(['zero','one']):
            m.emit(tag+':',f'DRIVE 1,{1-level},1',delays(h-1),
                   f'DRIVE 1,{level},1',delays(h-3),'RET')
    return m.source()


def build_image(d,role,addr,value,flip):
    text=source(role)
    (d/'wave.ppe').write_text(text)
    encode=lambda t:assemble(t,encoder=encode_v6,limit=256)
    words=encode(text)
    other=encode(text.replace('CALL zero','CALL one'))
    changes=[i for i,(a,b) in enumerate(zip(words,other)) if a!=b]
    assert len(changes)=={20:17,27:32,28:56}[role]
    diagnostic=encode((ROOT/'programs/uart_tx.ppe').read_text())
    crc=binascii.crc_hqx(b''.join(v.to_bytes(2,'big') for v in diagnostic),65535)
    header=f'static constexpr unsigned role={role}, addr={addr}, value={value}, flip={flip};\n'
    for name,typ,arr in [('code','u16',words),('positions','u8',changes),('diag','u16',diagnostic)]:
        header+=f'static constexpr {typ} {name}[]={{'+','.join(map(str,arr))+'};\n'
    header+=f'static constexpr u16 call_one={other[changes[0]]};\n'
    header+=f'static constexpr Image report_image={{diag,{len(diagnostic)},{crc}}};\n'
    (d/'config.hpp').write_text(header)
    return len(words)
