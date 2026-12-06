# SPDX-License-Identifier: Apache-2.0
"""Measure a modeled IDCODE/BYPASS chain and read reset-selected data registers."""
from .host import DONE, FAULT
from .resident import link
from .jtag_release import safe_idle_release


def source(kind, max_bits=160):
    if type(max_bits)!=int or not 8<=max_bits<=248 or max_bits%8:
        raise ValueError("max_bits must be a multiple of 8 in 8..248")
    if kind not in ('measure','read'):raise ValueError('expected measure or read')
    enter="""# Clock at 50 MHz. TCK/TMS/TDI/TDO on lanes 0/1/2/3.
DRIVE 7, 2, 0
DRIVE 7, 2, 7
COUNT 5
reset_tap:
CALL clock
LOOP reset_tap
DRIVE 2, 0, 2
CALL clock
DRIVE 2, 2, 2
CALL clock
DRIVE 2, 0, 2
CALL clock
CALL clock
"""
    marker=f"""# With TDI low, replace the captured bits with zeros.
COUNT {max_bits}
flush:
CALL clock
LOOP flush
EXPECT 3, 0
# Inject one high bit, then send zeros.
DRIVE 4, 4, 4
CALL clock
DRIVE 4, 0, 4
"""
    # Keep all scheduled samples in Shift-DR. The last additional shift
    # uses TMS high to exit, followed by Update-DR and Run-Test/Idle.
    return safe_idle_release(enter+(marker if kind=='measure' else '')
       + f"COUNT {max_bits//8}\nbytes:\n"+"CALL one_bit\n"*8
       + """RXPUT FOREVER
LOOP bytes
DRIVE 2, 2, 2
CALL clock
CALL clock
DRIVE 2, 0, 2
CALL clock
END
one_bit:
SAMPLE 3, LSB
clock:
DRIVE 1, 1, 1
DELAY 24
DRIVE 1, 0, 1
DELAY 24
RET
""")


def image(max_bits=160):
    return link([(k,source(k,max_bits)) for k in ('measure','read')])


def parse(marker,captured):
    if not marker or len(marker)!=len(captured):raise ValueError('incomplete matching scans')
    a=int.from_bytes(marker,'little');b=int.from_bytes(captured,'little')
    if not a or a&(a-1):raise ValueError('missing or ambiguous return pulse')
    length=a.bit_length()
    if b>>length:raise ValueError('unexpected data after the measured chain')
    items=[];offset=0
    while offset<length:
        if (b>>offset)&1:
            if offset+32>length:raise ValueError('truncated IDCODE')
            ident=(b>>offset)&0xffffffff
            if ident==0xffffffff:raise ValueError('invalid all-ones IDCODE')
            items.append(ident);offset+=32
        else:items.append(None);offset+=1
    return items


def scan(host,max_bits=160,polls=100000):
    """Return IDCODE words and None for one-bit BYPASS entries, nearest TDO first."""
    if polls<=0:raise ValueError('poll limit must be positive')
    words,seg=image(max_bits);host.load(words)
    def execute(name):
        window=seg[name];host.select(window['first'],window['last']);host.start();buf=bytearray()
        for _ in range(polls):
            st=host.status()
            if st==FAULT:raise ValueError('chain did not return a valid flush level')
            b=host.pop()
            if b is not None:buf.append(b)
            elif st==DONE:
                if len(buf)!=max_bits//8:raise ValueError('incomplete chain sample')
                return buf
        host.park();raise TimeoutError('host scan deadline')
    return parse(execute('measure'),execute('read'))
