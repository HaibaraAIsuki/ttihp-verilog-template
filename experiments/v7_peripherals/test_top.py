# SPDX-License-Identifier: Apache-2.0
"""Exercise the public top level via the serial host and a separate pin-level PHY."""
import random, json, argparse
from pathlib import Path
from verification.top_sim import Top
from tools.host import CheckedHost, DONE, FAULT
from .firmware import ws_image, mdio_image
from .checks import ws_decode, mdio_decode, cases


class Device:
    def __init__(self, kind, phy, reg, value, failure):
        self.kind=kind
        self.identity=(phy<<5)|reg
        self.value=value
        self.failure=failure
        self.on=False
        self.last=0
        self.rows=[]
        self.events=[]
        self.requests=[]
        self.sink=failure=='busy'

    def inspect(self, t):
        oe=t.state>>8
        val=t.state&255
        mdc=oe&val&1
        if self.kind!='ws' and mdc and not self.last:
            self.requests.append(0 if oe&2 or self.sink else 1)
        if self.kind=='read' and self.last and not mdc and not self.failure:
            pos=len(self.requests)
            if pos==47:
                # Respond only to a valid request for this address.
                header=int(''.join(map(str,self.requests[32:46])),2)
                self.on=header==(6<<10|self.identity)
            if self.on:
                self.sink=pos==47 or (48<=pos<64 and not (self.value>>(63-pos)&1))
        self.last=mdc
        bias=0xfe & ~(int(self.sink)<<1)
        t.pins(bias)
        pin=(bias&~oe)|(val&oe)
        row=(t.time,pin&15,oe,val)
        if not self.rows or self.rows[-1][1:]!=row[1:]:
            self.rows.append(row)


def run(lib,case):
    kind,phy,reg,value,fail=case
    p=Device(*case)
    t=Top(lib,p,half=5,host_type=CheckedHost)
    h=t.host
    try:
        if kind=='ws':
            word=value.to_bytes(3,'big')
            h.load(ws_image())
            for v in word[1:3-(fail or 0)]:
                assert h.push(v)
            h.start(word[0])
            t.advance(35000)
            got=ws_decode(p.rows,word[:3-(fail or 0)],not fail)
        else:
            rd=kind=='read'
            h.load(mdio_image(phy,reg,rd),2)
            if not rd:
                assert h.push(value&255)
            h.start(value>>8)
            t.advance(5000)
            got=mdio_decode(p.rows,phy,reg,rd,value,fail)
            if rd and not fail:
                assert [h.pop(),h.pop(),h.pop()]==[value>>8,value&255,None]
                assert h.page(0)==value&255
        status=h.status()
        assert status==(FAULT if fail else DONE),(status,case)
        assert not h.page(2)&1 and t.state>>8==0
        return dict(case=case,status=status,decoded=got)
    finally:
        t.close()


if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('library')
    a.add_argument('output',type=Path)
    a.add_argument('--random',type=int,default=64)
    args=a.parse_args()
    result=[run(args.library,c) for c in cases(random.Random(0x7278),args.random)]
    args.output.write_text(json.dumps(result,indent=2)+'\n')
    print('Public pin simulation',args.library,len(result),'matched')
