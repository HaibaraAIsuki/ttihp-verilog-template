# SPDX-License-Identifier: Apache-2.0
"""Whole-frame examples with Python zlib as an independent Ethernet FCS oracle."""
import zlib
from pathlib import Path

def with_fcs(body):
    return body + zlib.crc32(body).to_bytes(4,'little')

def nibbles(data):
    return [x for b in data for x in (b & 15,b >> 4)]

def dibits(words):
    return [x for w in words for x in (w & 3, w >> 2)]

def pattern(size):
    return bytes((123*i+71+(i>>3)) & 255 for i in range(size))

count = 0
clocks = 0

def case(label, mode, rows):
    global count, clocks
    count += 1
    print(f'{count:02d} {label:<24} mode={mode} edges={len(rows)}')
    stimulus.write(f'{count} {mode} {len(rows)}\n')
    for row in rows:
        stimulus.write('%02x %02x %x %02x %x\n' % tuple(row))
    clocks += len(rows) + 1

def receive(label, mode, words, token, *, er=False, last_er=False, blocked=False, tail=False):
    rep=1 if mode&1 else 10
    stream=dibits(words)
    # Exercise carrier indication with zero data before the first 01.
    first=3*rep
    stop=first+(len(stream)+1)*rep
    drain=stop+rep+2
    total=drain+7
    rows=[[0x60,0,0,0,0] for i in range(total)]
    for i in range(first):
        rows[i][1]=64
    for i,bit in enumerate(stream):
        carrier=0 if tail and i>=len(stream)-8 and i%2==0 else 64
        for k in range(rep):
            rows[first+i*rep+k][1]=carrier|(bit<<4)
    bad_at=total
    if er or last_er:
        bad_at=stop if last_er else first+17*rep+rep-1
        rows[bad_at][1]|=128
    if blocked:
        for i in range(drain):
            rows[i][0]=0x40
        for i in range(first+rep+1,drain):
            rows[i][3]=32+words[0]
        for i,v in enumerate(words[:3]+[16+token]):
            rows[drain+i][3]=32+v
        bad_at=min(bad_at,first+7*rep)
    else:
        for i,v in enumerate(words+[16+token]):
            rows[first+(2*i+1)*rep+1][3]=32+v
    if token:
        bad_at=min(bad_at,stop)
    for i in range(bad_at+1,total):
        rows[i][4]=1
    case(label,mode,rows)

def transmit(mode, size):
    rep=1 if mode&1 else 10
    data=pattern(size)
    body=data.ljust(60,b'\x00')
    wire=dibits([5]*15+[13]+nibbles(with_fcs(body)))
    rows=[[0x60,0,0,0,0] for _ in range(len(wire)*rep+8)]
    src=nibbles(data)
    for i,v in enumerate(src):
        idx=0 if i==0 else (32+2*i)*rep
        rows[idx][0]|=16+v+(128 if i==len(src)-1 else 0)
    for i,v in enumerate(wire):
        for j in range(rep):
            rows[1+i*rep+j][2]=4+v
    case(f'TX body {size} bytes',mode,rows)

with Path('vectors.txt').open('w') as stimulus:
    for mode in range(4):
        data=nibbles(with_fcs(pattern(60)))
        full=[5]*15+[13]+data
        receive('RX normal and DV tail',mode,full,0,tail=True)
        receive('RX error between samples',mode,full,1,er=True)
        receive('RX error on terminal',mode,full,1,last_er=True)
        receive('RX unavailable host',mode,full,2,blocked=True)
        receive('RX damaged FCS',mode,full[:-1]+[full[-1]^8],4 if mode&2 else 0)
        if mode<2:
            continue
        for n in range(8,16):
            receive(f'RX {n} prefix fives',mode,[5]*n+[13]+data,0)
        for n in (63,64,1518,1519,2042):
            receive(f'RX {n} incl FCS',mode,[5]*10+[13]+nibbles(with_fcs(pattern(n-4))),
                    0 if 64<=n<=1518 else 8)
        receive('RX invalid early D',mode,[5]*7+[13]+[5]*7+[13]+data,8)
        receive('RX missing D',mode,[5]*16+data,8)
        receive('RX odd nibble',mode,full+[6],12)
        for n in (1,59,60,61,1514):
            transmit(mode,n)
print(f'Generated {count} cases and {clocks} rising edges including one reset per case')
