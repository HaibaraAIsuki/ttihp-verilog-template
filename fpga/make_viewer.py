#!/usr/bin/env python3
"""Generate a self-contained local viewer for a small selection of board traces."""
import argparse
import hashlib
import json
from pathlib import Path


CASES=[
 ('I²C register read','i2c_target/',lambda r:'/r/' in r['name'] and 'wrong0/nack0' in r['name'],
  ['SCL','SDA','—','—'], 'The address, register index, repeated START, returned data and final NACK share two open-drain lines.'),
 ('I²C address NACK','i2c_target/',lambda r:'nack1' in r['name'] and 'wrong0' in r['name'],
  ['SCL','SDA','—','—'],'The target declines the address. The program sends STOP and then reports a fault.'),
 ('SPI full duplex','spi_target/3/',lambda r:True,['SCK','MOSI','MISO','CS_n'],
  'The target and controller shift independent bytes under active-low chip select.'),
 ('UART transmit','uart/tx/115200/',lambda r:'55' in r['name'],['TX','RX','—','—'],
  'An alternating byte makes the start bit, bit centers and stop interval easy to see.'),
 ('JTAG pause and resume','tap_pause/',lambda r:True,['TCK','TMS','TDI','TDO'],
  'The complete target sequence exercises Pause-IR, Pause-DR and Exit2 before returning to Idle.'),
 ('1-Wire Read ROM','onewire/',lambda r:'crcgood' in r['name'],['DQ','—','—','—'],
  'The independent target detects a reset pulse, signals presence, accepts 0x33 and returns eight ROM bytes.'),
 ('Independent-clock pulse','usb_spike/',lambda r:r.get('status_after_pulse')==0xa1 and r.get('pulses',[0])[0]>0,
  ['Lane 0','Lane 1','Lane 2','Lane 3'],'The separate USB oscillator injected a pulse. This filtered program remained armed until the host parked it.'),
 ('Output release','pad_release/end/f/f',lambda r:r['mask']==15 and r['value']==15,
  ['Lane 0','—','—','—'],'The chip releases a previously HIGH lane. Compare the raw output value with OE on the recorded release edge.'),
 ('Cooperative handover','resident/',lambda r:'cooperative_stop' in r['name'],['Signal','—','—','—'],
  'The stop request takes effect at the explicit program boundary after the last high interval.'),
]


EXTRAS=[
 ('Autonomous sensor report','autonomous_sensor/',lambda r:r.get('kind')=='good' and r.get('tx_frame') and r.get('baud')==115200,
  ['SCL','SDA','UART TX','—'],'The chip reads a register over I²C, then sends the returned byte on UART without host data traffic in between.'),
 ('Autonomous UART echo','autonomous_uart/',lambda r:r.get('kind')=='jitter' and r.get('tx_frame') and r.get('baud')==115200,
  ['TX','RX','—','—'],'The input and echoed frame occupy different lanes. The independent source varied incoming bit durations.'),
 ('Nine-clock bus recovery','bus_clear/',lambda r:r.get('case')=='release9' and r.get('khz')==400,
  ['SCL','SDA','—','—'],'The target releases SDA on the ninth pulse. PPE-1 then generates its own STOP and checks the bus.'),
 ('Read-only NOR identification','nor/',lambda r:r.get('identity')==0xef4018 and r.get('matched_identity') and r.get('half_period_clocks')==2,
  ['SCK','MOSI','MISO','CS_n'],'An edge-clocked NOR model recognizes 0x9F and returns EF 40 18. Within each byte the measured SCK rate is 12.5 MHz.'),
 ('32-bit TAP identification','idcode/',lambda r:r.get('initial_tap')==0,
  ['TCK','TMS','TDI','TDO'],'The target shifts 32 identification bits. The clock pauses when the host-side result queue fills.'),
 ('Sub-cycle deselection','half_reset/deselect/',lambda r:r.get('guarded') and not r.get('sampled_pulse_widths') and r.get('reset_detected'),
  ['Active output','—','—','Async pulse'],'A separate hardware latch detected the pulse even though the 50 MHz recorder did not sample it high. The guarded design released the output and invalidated the old image.'),
]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('run',type=Path);p.add_argument('out',type=Path)
    p.add_argument('--release-baseline',type=Path,help='Optional prior build with a pad_reference recording')
    p.add_argument('--additional',type=Path,action='append',default=[],help='Tagged board runs for application-level traces')
    a=p.parse_args(); summary=json.loads((a.run/'summary.json').read_text())
    src=a.run/'tests.ndjson';lines=src.read_text().splitlines()
    rows=[json.loads(l) for l in lines]
    bit=summary.get('bit_sha256')
    if not bit:
        pts=[json.loads(l) for l in (a.run.parent/'epochs.ndjson').read_text().splitlines()]
        pt=next(v for v in pts if a.run.name==f"epoch{v['epoch']:04}")
        assert pt['seed']==summary['seed'] and pt['evidence_sha256']==hashlib.sha256(src.read_bytes()).hexdigest()
        bit=pt['bit_sha256']
    data=[]
    for title,prefix,where,names,desc in CASES:
        idx=next((i for i,r in enumerate(rows) if r.get('ok') and r.get('trace') and
                 r['name'].startswith(prefix) and where(r)),None)
        if idx is None: continue
        row=rows[idx]
        data.append(dict(title=title,case=row['name'],trace=row['trace'],lanes=names,desc=desc,
                         status=row.get('status',row.get('status_after_pulse')),
                         result=row.get('result'),bit=bit,seed=summary['seed'],
                         record_sha256=hashlib.sha256((lines[idx]+'\n').encode()).hexdigest()))
    if a.release_baseline:
        m=json.loads((a.release_baseline/'summary.json').read_text());b=a.release_baseline.parent/'board.bit'
        for line in (a.release_baseline/'tests.ndjson').read_bytes().splitlines(keepends=True):
            r=json.loads(line)
            if r['name']=='pad_release/end/f/f' and r.get('ok'):
                data.insert(next(i for i,v in enumerate(data) if v['title']=='Output release'),dict(
                    title='Output release before revision',case=r['name'],trace=r['trace'],lanes=['Lane 0','—','—','—'],
                    desc='Earlier silicon design model. The raw value and OE both change on the sampled release edge. Both versions run in volatile Zynq fabric.',
                    status=r['status'],result=r['result'],bit=hashlib.sha256(b.read_bytes()).hexdigest(),seed=m['seed'],
                    record_sha256=hashlib.sha256(line).hexdigest()));break
    for extra_run in [a.run,*a.additional]:
        m=json.loads((extra_run/'summary.json').read_text())
        h=m.get('bit_sha256') or hashlib.sha256((extra_run.parent/'board.bit').read_bytes()).hexdigest()
        raw=(extra_run/'tests.ndjson').read_bytes().splitlines(keepends=True)
        pairs=[(json.loads(line),line) for line in raw]
        for title,prefix,where,names,desc in EXTRAS:
            if any(d['title']==title for d in data):continue
            item=next(((r,line) for r,line in pairs if r.get('ok') and r.get('trace') and r['name'].startswith(prefix) and where(r)),None)
            if item is None:continue
            r,line=item
            keys=('expected_sensor','baud','input_byte','identity','initial_tap','reset_detected','async_emission_latch','stale_start_status','remote','required_setup','firmware_words')
            meta={k:r[k] for k in keys if k in r and k!='firmware_words'}
            data.append(dict(title=title,case=r['name'],trace=r['trace'],lanes=names,desc=desc,status=r.get('status',r.get('post_pulse_status')),
                             result=r.get('result'),bit=h,seed=m['seed'],evidence=meta,record_sha256=hashlib.sha256(line).hexdigest()))
    if not data: raise SystemExit('no matching waveforms')
    a.out.mkdir(parents=True,exist_ok=True)
    (a.out/'waveforms.json').write_text(json.dumps(data,separators=(',',':'))+'\n')
    template=Path(__file__).with_name('viewer.template.html').read_text()
    (a.out/'waveforms.html').write_text(template.replace('/* EMBEDDED_RECORDS */',json.dumps(data,separators=(',',':'))))

if __name__=='__main__':main()
