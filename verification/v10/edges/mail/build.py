# SPDX-License-Identifier: Apache-2.0
"""Build formal fixture from the released wiring, plus a matching RV32I test."""
import binascii
import pathlib
import sys
src=pathlib.Path(sys.argv[1])/'src'
here=pathlib.Path(__file__).resolve().parent
def batch(end):
    return [
        [0xa3ac,0xa453,0xa108,end],                # write AC53 then FAIL / END
        [0x1003,0xa110,0xa108,0],                  # SNAP 0 one edge later, publish copy
        [0x1004,0xa110,0xa108,0],                  # SNAP 0 two edges later, publish copy
        [0x1003,0xa114,0x9104,0,0xa301,0xa108,0],  # FRESH 0 one edge later, publish if set
    ]
def seal(p):
    return binascii.crc_hqx(b''.join(x.to_bytes(2,'big') for x in p),0xffff)
def image(end):
    for i,p in enumerate(batch(end)):
        for x in [0x10000,*[0x20000|x for x in p],0xd0000|seal(p)]:
            yield 0x4080+4*i, x
    yield 0x4028,15
    yield 0x402c,1
case=[]
firmware=[]
for w,variant in enumerate((0xe000,0)):
    firmware.append(',\n'.join('{0x%x,0x%x}'%x for x in image(variant)))
for t,((a,f),(b,e)) in enumerate(zip(image(0xe000),image(0)),1):
    assert a==b
    case.append(f"    {t}: begin a=32'h{a:x}; d=fail_case ? 32'h{f:x} : 32'h{e:x}; end")
pathlib.Path('transactions.h').write_text('static const unsigned txns[2][%d][2]={\n{'%t+'},\n{'.join(firmware)+'}};\n')
