"""Independent digital link partners and protocol decoders for ACZ702.

The host compiles signals for the FPGA test fixture and decodes measurements
without reading the instruction memory or progress state inside the DUT.
"""
def drive(mask, val):
    return 0x100000 | mask << 4 | val


def hold(n):
    assert 1 <= n <= 0x100000
    return 0x200000 | (n - 1)


def wait(mask, val, oe=False):
    return (0x400000 if oe else 0x300000) | mask << 4 | val


def bits(value, n, msb):
    return [(value >> (n-1-i if msb else i)) & 1 for i in range(n)]


def byte(seq, msb):
    return sum(v << (len(seq)-1-i if msb else i) for i,v in enumerate(seq))


def uart_source(data, period=434, launch=32, stop=1, glitch=None, widths=None):
    code = [hold(launch)]
    if glitch:
        return code + [drive(2,0),hold(glitch-1),drive(2,2),0]
    levels = [0]+bits(data,8,False)+[stop]
    widths = widths or [period]*10
    for v,n in zip(levels,widths):
        code += [drive(2, v<<1),hold(n-1)]
    return code+[drive(2,2),0]


def uart_check(rows, data, period):
    begins = [r.t for p,r in zip(rows,rows[1:]) if p.pins & 1 and not r.pins & 1]
    assert begins
    start = begins[0]
    levels = [0]+bits(data,8,False)+[1]
    for i,v in enumerate(levels):
        t = start + i*period + period//2
        obs = next(r for r in reversed(rows) if r.t <= t)
        assert obs.oe & 1 and (obs.pins & 1) == v, (i,t,obs)
    changed = [(r.t-start, r.pins&1) for p,r in zip(rows,rows[1:])
               if r.t >= start and (p.pins ^ r.pins) & 1]
    expected = [(i*period,v) for i,v in enumerate(levels) if i==0 or v != levels[i-1]]
    assert changed == expected, (changed,expected)
    released = [r.t for p,r in zip(rows,rows[1:]) if (p.oe & 1) and not (r.oe & 1)]
    assert released == [start+10*period], (released,start,period)


def spi_source(mode,data):
    cpol, cpha = mode>>1, mode&1
    code = [wait(8,0)]
    for bit in bits(data,8,True):
        if cpha: code += [wait(1,1-cpol)]
        code += [drive(4,bit<<2)]
        if not cpha: code += [wait(1,1-cpol)]
        code += [wait(1,cpol)]
    return code+[wait(8,8),drive(0,0),0]


def spi_check(rows,mode,mosi,miso):
    polarity,phase = mode>>1,mode&1
    enabled = [r for r in rows if not (r.pins & 8)]
    assert enabled and (enabled[0].pins & 1) == polarity
    transitions = [(r.t,r.pins&1) for p,r in zip(rows,rows[1:])
                   if not (r.pins&8) and ((r.pins^p.pins)&1)]
    edges = [r for p,r in zip(rows,rows[1:])
             if not r.pins&8 and (p.pins^r.pins)&1 and (r.pins&1) == (polarity if phase else 1-polarity)]
    assert len(edges)==8 and len(transitions)==16, (edges,transitions)
    intervals = [b[0]-a[0] for a,b in zip(transitions,transitions[1:])]
    assert all(i==25 for i in intervals), intervals
    assert byte([(r.pins>>1)&1 for r in edges],True)==mosi
    assert byte([(r.pins>>2)&1 for r in edges],True)==miso
    assert all((r.oe&0xb)==0xb and not (r.oe&4) for r in enabled)


def i2c_source(read, data=0, nack=0, stretch=0, stretch_at=0, stop_at=None):
    """Data target samples writes; ACK index is 1-based, zero means ACK all."""
    # The target may stretch the first data bit of byte 'stretch_at'.
    code = [wait(3,1), wait(1,0)]
    nbytes = 3 if read else 2
    for b in range(nbytes):
        if b == 2:
            code += [wait(3,3), wait(3,1), wait(1,0)]
        if stretch and b == stretch_at:
            code += [drive(1,0),wait(1,0,oe=True),hold(stretch),drive(0,0)]
        for _ in range(8): code += [wait(1,1),wait(1,0)]
        if nack == b+1:
            return code+[drive(0,0),0]
        code += [drive(2,0),wait(1,1),wait(1,0),drive(0,0)]
        if stop_at == b: return code+[0]
    if read:
        for bit in bits(data,8,True):
            code += [drive(0 if bit else 2,0),wait(1,1),wait(1,0)]
        code += [drive(0,0),wait(1,1),wait(1,0)]
    return code+[0]


def i2c_decode(rows):
    """Return the observed sequence of START, nine-clock byte/ACK and STOP."""
    events=[]
    shift=[]
    in_frame=False
    for p,r in zip(rows,rows[1:]):
        a,b=p.pins&3,r.pins&3
        assert (r.oe & r.val & 3) == 0, r
        if a==3 and b==1:
            assert len(shift)<=1, shift
            events.append("Sr" if in_frame else "S")
            in_frame=True
            shift=[]
        elif a==1 and b==3:
            assert in_frame and len(shift)<=1, (events,shift)
            events.append("P")
            shift=[]; in_frame=False
        elif in_frame and not (a&1) and b&1:
            shift.append(b>>1)
            if len(shift)==9:
                events.append((byte(shift[:8],True),shift[-1]))
                shift=[]
    return events


# IEEE 1149.1 TAP state transitions, indexed by current state and sampled TMS.
TAP = [(1,0),(1,2),(3,9),(4,5),(4,5),(6,8),(6,7),(4,8),(1,2),
       (10,0),(11,12),(11,12),(13,15),(13,14),(11,15),(1,2)]


def jtag_source(dr,n=8,ir_bits=4):
    # Drive TDO after entry to ShiftDR and before the first sample. Sequence
    # is independent of instruction timing; only resolved TCK is observed.
    code=[wait(1,1,oe=True), wait(1,0)]
    for _ in range(5+1+4+ir_bits+4): code += [wait(1,1),wait(1,0)]
    for bit in bits(dr,n,False):
        code += [drive(8,bit<<3),wait(1,1),wait(1,0)]
    return code+[0]


def jtag_check(rows,tx,rx,ir=2,n=8,ir_bits=4,initial=0):
    state=initial; states=[]; ir_in=[]; dr_in=[]; dr_out=[]
    for p,r in zip(rows,rows[1:]):
        if (r.oe&1 and r.pins&1 and not p.pins&1):
            tms,tdi,tdo = (r.pins>>1)&1,(r.pins>>2)&1,(r.pins>>3)&1
            states.append((state,tms,r.t))
            if state==4:
                dr_in.append(tdi); dr_out.append(tdo)
            if state==11:
                ir_in.append(tdi)
            state=TAP[state][tms]
    assert all(t==1 for _,t,_ in states[:5])
    assert states[5][0]==0 and state==1, states
    assert len(states)==5+1+4+ir_bits+4+n+2, states
    # Reset prefix can traverse a pre-existing Shift state. Discard the
    # optional pre-reset clocks from the scan values.
    assert byte(ir_in[-ir_bits:],False)==ir and len(ir_in)>=ir_bits, ir_in
    assert byte(dr_in[-n:],False)==tx & ((1<<n)-1), (dr_in,tx,n)
    assert byte(dr_out[-n:],False)==rx & ((1<<n)-1), (dr_out,rx,n)


def pulse_source(value, widths=(8,24), phase=16):
    code = [hold(phase)]
    for bit in bits(value,8,False):
        n=widths[bit]
        code += [drive(1,1),hold(n-1),drive(1,0),hold(31-n)]
    return code+[0]

def i2c_timing(rows,khz):
    """Digital timing at 20 ns/clock, UM10204 Rev 7, Table 10."""
    period,lo,hi,sta_hold,sta_setup,sto_setup,sda_setup,bfree = (
        (500,235,200,200,235,200,13,235) if khz==100 else (125,65,30,30,30,30,5,65))
    last_rise=last_fall=last_sda=last_start=last_stop=None
    metrics={"period":[],"low":[],"high":[],"start_hold":[],"restart_setup":[],
             "stop_setup":[],"data_setup":[],"bus_free":[]}
    def minimum(key,a,b,limit):
        if a is not None:
            d=b-a
            assert d>=limit,(key,d,limit,b)
            metrics[key].append(d)
    for p,r in zip(rows,rows[1:]):
        a,b=p.pins&3,r.pins&3
        if a==b: continue
        if a==3 and b==1:
            minimum('restart_setup',last_rise,r.t,sta_setup)
            minimum('bus_free',last_stop,r.t,bfree)
            last_start=r.t
        if a==1 and b==3:
            minimum('stop_setup',last_rise,r.t,sto_setup)
            last_stop=r.t
        if (a^b)&2: last_sda=r.t
        if not a&1 and b&1:
            minimum('period',last_rise,r.t,period)
            minimum('low',last_fall,r.t,lo)
            minimum('data_setup',last_sda,r.t,sda_setup)
            last_rise=r.t
        if a&1 and not b&1:
            minimum('high',last_rise,r.t,hi)
            minimum('start_hold',last_start,r.t,sta_hold)
            last_start=None
            last_fall=r.t
    minimum('bus_free',last_stop,rows[-1].t,bfree)
    return {k:min(v) for k,v in metrics.items() if v}
