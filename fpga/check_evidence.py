#!/usr/bin/env python3
"""Offline checks of selected physical records and deliberately damaged waveforms."""
import argparse
import json
from pathlib import Path
import sys
sys.dont_write_bytecode=True
from link import Row
from peers import i2c_decode,i2c_timing,spi_check,uart_check,TAP,byte


def must_fail(fn):
    try: fn()
    except AssertionError: return
    raise AssertionError('a deliberately damaged trace passed')


def one(rec):
    rows=[Row(*r) for r in rec['trace']]
    assert rows[0].t==0 and all(a.t<b.t for a,b in zip(rows,rows[1:]))
    assert rows[-1].oe==0
    title=rec['title']
    if title.startswith('I²C'):
        _,khz,kind,addr,payload,wrong,nack=rec['case'].split('/')
        khz=int(khz); addr=int(addr,16); payload=int(payload,16)
        valid=i2c_decode(rows)
        if title=='I²C register read':
            assert valid==['S',(addr<<1,0),(payload,0),'Sr',(addr<<1|1,0),(rec['result'],1),'P']
        else: assert valid==['S',(addr<<1,1),'P']
        i2c_timing(rows,khz)
        # Corrupt an enabled open-drain driver so that it drives HIGH.
        bad=list(rows); j=next(j for j,r in enumerate(rows) if r.oe&1)
        bad[j]=Row(bad[j].t,bad[j].raw|1<<16)
        must_fail(lambda:i2c_decode(bad))
        # Compress the entire timing axis. All bytes remain identifiable.
        bad=[Row(r.t//4,r.raw) for r in rows]
        must_fail(lambda:i2c_timing(bad,khz))
        return 2
    if title.startswith('SPI'):
        _,mode,tx,rx=rec['case'].split('/')
        mode,tx,rx=int(mode),int(tx,16),int(rx,16)
        spi_check(rows,mode,tx,rx)
        must_fail(lambda:spi_check(rows,mode,tx^1,rx))
        must_fail(lambda:spi_check([Row(r.t*2,r.raw) for r in rows],mode,tx,rx))
        return 2
    if title=='UART transmit':
        _,_,baud,val=rec['case'].split('/')
        baud,val=int(baud),int(val,16); period=round(50e6/baud)
        uart_check(rows,val,period)
        must_fail(lambda:uart_check(rows,val^1,period))
        must_fail(lambda:uart_check(rows,val,period+1))
        return 2
    if title.startswith('Autonomous'):
        from forward import uart_frame
        meta=rec['evidence'];sensor='sensor' in title
        byte0=meta['expected_sensor' if sensor else 'input_byte'];lane=2 if sensor else 0
        got=uart_frame(rows,lane,round(50e6/meta['baud']));assert got[0]==rec['result']==byte0
        if sensor:
            ev=i2c_decode(rows);assert ev[-2:]==[(byte0,1),'P']
        return 0
    if title=='Nine-clock bus recovery':
        edges=[rr for p,rr in zip(rows,rows[1:]) if not p.pins&1 and rr.pins&1]
        assert len(edges)==10 and not any(v.oe&2 for v in edges[:-1]) and edges[-1].oe&2
    if title=='Read-only NOR identification':
        from fast_spi import edges,realized
        x,pins=edges(rows,0);times=[r.t for r in pins]
        assert byte([v.pins>>1&1 for v in pins[:8]],True)==0x9f
        data=realized(rows,times,False);assert byte(data[8:],True)==rec['evidence']['identity']
        for j in range(4):
            k=x[j*16:j*16+16];assert all(r.t-p.t==2 for p,r in zip(k,k[1:]))
    if title=='32-bit TAP identification':
        st=rec['evidence']['initial_tap'];tdo=[]
        for p,r in zip(rows,rows[1:]):
            if not p.pins&1 and r.pins&1 and r.oe&1:
                if st==4:tdo.append(r.pins>>3&1)
                st=TAP[st][r.pins>>1&1]
        assert st==1 and byte(tdo[-32:],False)==int(rec['evidence']['identity'],16)
    if title=='Sub-cycle deselection':
        assert rec['status']==0xa0 and rec['evidence']['stale_start_status']==0xa4 and rec['evidence']['async_emission_latch']==1
        assert not any(r.pins&8 for r in rows) and any(r.oe&1 for r in rows)
    if title.startswith('Output release'):
        def staged(tr):
            i=next(i for i in range(1,len(tr)) if tr[i-1].oe==15 and tr[i].oe==0)
            assert tr[i].pins==15 and tr[i-1].val==15
            if title.endswith('before revision'): assert tr[i].val==0
            else: assert tr[i].val==15 and tr[i+1].t==tr[i].t+1 and tr[i+1].val==0
        staged(rows)
        i=next(i for i in range(1,len(rows)) if rows[i-1].oe==15 and rows[i].oe==0)
        bad=list(rows); bad[i]=Row(rows[i].t,rows[i].raw^(15<<16)); must_fail(lambda:staged(bad))
        return 1
    if title.startswith('JTAG'):
        initial=int(rec['case'].split('/')[1]); state=initial
        before=[]
        for p,r in zip(rows,rows[1:]):
            if not p.pins&1 and r.pins&1 and r.oe&1:
                before.append(state); state=TAP[state][(r.pins>>1)&1]
        assert state==1 and {6,7,13,14}<=set(before)
    if title.startswith('1-Wire'):
        seq=[r.t for p,r in zip(rows,rows[1:]) if not p.oe&1 and r.oe&1]
        ends=[r.t for p,r in zip(rows,rows[1:]) if p.oe&1 and not r.oe&1]
        widths=[e-s for e,s in zip(ends,seq)]
        assert len(widths)==73 and widths[0]==24584
        assert byte([int(v==300) for v in widths[1:9]],False)==0x33
        assert widths[9:]==[100]*64
    if title.startswith('Independent'):
        assert rec['status']==0xa1
    return 0


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('records',nargs='?',type=Path,default=Path(__file__).with_name('evidence')/'waveforms.json')
    args=p.parse_args(); records=json.loads(args.records.read_text())
    count=sum(one(r) for r in records)
    print(f'{len(records)} physical trace records checked, {count} deliberate mutation checks rejected.')

if __name__=='__main__':main()
