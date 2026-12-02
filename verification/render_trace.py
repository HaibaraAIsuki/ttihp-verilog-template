"""Render an actual FPGA trace. No values are inferred between recorded events except hold."""
import argparse
from html import escape
import json
from pathlib import Path


def render(record):
    rows = record["trace"]
    t1 = rows[-1][0] + 12
    t0 = max(rows[0][0], t1 - 465)
    samples = {
      "SCL": lambda raw: (raw >> 4) & 1,
      "SDA": lambda raw: (raw >> 5) & 1,
      "SDA drive low": lambda raw: raw & 2 != 0,
      "Fault": lambda raw: (raw >> 20) & 4 != 0
    }
    width,height = 840,258
    x0,x1 = 142,804
    to_x = lambda t: x0 + (t-t0)*(x1-x0)/(t1-t0)
    elements = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
       '<title id="title">The programmable I²C controller ends a rejected transfer</title>',
       '<desc id="desc">The controller pulls SDA low, releases SCL, releases SDA for STOP and subsequently reports fault. Signals are from an FPGA internal trace.</desc>',
       f'<rect width="{width}" height="{height}" rx="8" fill="#fff"/>',
       '<g font-family="system-ui, sans-serif" fill="#1b3043">',
       '<text x="18" y="27" font-size="17" font-weight="bold">I²C address NACK, STOP and fault on the Zynq board</text>',
       '<text x="18" y="49" font-size="12">Digital levels inside programmable logic · 50 MHz system clock · 20 ns per tick</text>']
    for t in range(((t0+49)//50)*50,t1,50):
        x=to_x(t)
        elements += [f'<path d="M{x:.1f} 66V224" stroke="#d7dfe7"/>', f'<text x="{x:.1f}" y="243" text-anchor="middle" font-size="10">{t}</text>']
    for i,(label,fn) in enumerate(samples.items()):
        ybase = 92 + i*38
        y=lambda v:ybase-18*int(bool(v))
        v=fn(rows[0][1])
        for t,raw in rows:
            if t <= t0: v=fn(raw)
        path=f'M{x0} {y(v)}'
        for t,raw in rows:
            if not t0<t<t1: continue
            w=fn(raw)
            if bool(v)!=bool(w):
                path+=f' H{to_x(t):.1f} V{y(w)}'
                v=w
        path+=f' H{x1}'
        color=('#157895','#257044','#6e4996','#a73f35')[i]
        elements.extend([f'<text x="18" y="{ybase-2}" font-size="13">{escape(label)}</text>',
             f'<path d="{path}" fill="none" stroke="{color}" stroke-width="2.6" stroke-linejoin="round"/>'])
    elements+=['<text x="18" y="243" font-size="11">Engine tick</text>','</g></svg>']
    return "\n".join(elements)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('record',type=Path)
    p.add_argument('svg',type=Path)
    a=p.parse_args()
    a.svg.write_text(render(json.loads(a.record.read_text()))+'\n')

if __name__=='__main__': main()
