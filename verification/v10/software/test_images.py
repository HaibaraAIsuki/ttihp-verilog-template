#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Exercise the assembler API, CLI encodings and the checked-in ROM fixtures."""
import binascii
from contextlib import contextmanager
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[3]
PROGRAMS = ROOT/'programs/v10'
SDK = ROOT/'sdk'
sys.path.insert(0, str(SDK))
import assembler as a

counts = dict(valid=0, rejected=0, cli=0)


def compile_code(s):
    return a.assemble(s, encoder=a.encode_b601,limit=128)


@contextmanager
def rejects():
    try:
        yield
    except a.AssemblyError:
        counts['rejected'] += 1
    else:
        raise AssertionError('accepted an invalid program')


def cmd(*args, error=False):
    p = subprocess.run([sys.executable, '-IB', SDK/'assembler.py', *args],
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    assert p.returncode in ((1,2) if error else (0,)),(args,p.stderr)
    assert bool(p.stderr) == error and b'Traceback' not in p.stderr
    counts['cli'] += 1
    return p.stdout


def test(root):
    assert __debug__
    for lane in range(4):
        for level in range(2):
            for target in range(128):
                words = compile_code(f'GUARD {lane},{level},{target}\n'+'END\n'*127)
                assert len(words)==128 and words[0] == (0xd100 | lane<<10 | level<<9 | target)
                counts['valid'] += 1
    assert compile_code('start: GUARD 1,1,last\ndisarm\nlookup 0\nLOOKUP 1\nlast: BEQ start') == [
            0xd704,0xa10a,0xa580,0xa5c0,0x9100]
    assert compile_code('SNAP\nSNAP 1\nFRESH 0\nTXFROMRX') == [0xa107,0xa111,0xa114,0xa101]
    for bad in ('GUARD -1,1,0', 'GUARD 4,1,0', 'GUARD 3,2,0', 'GUARD 0,0,1', 'GUARD 0,0',
                'GUARD 1,1,last\nlast:', 'DISARM 1','LOOKUP 2','LOOKUP -1','LOOKUP 1,0',
                'LOOKUP', 'GUARD 1,0,no_label', 'A: END\nA: END','', 'END\n'*129):
        with rejects():
            compile_code(bad)
    for op in ('GUARD 0,1,0','DISARM','LOOKUP 1'):
        for name,encoder in a.ENCODERS.items():
            if name!='b601':
                with rejects():
                    a.assemble(op,encoder=encoder)
    table = [int(w,16) for w in (PROGRAMS/'rom.hex').read_text().split()]
    for code,tbl in [([],table),([0]*129,table),([0],table[1:]),([0],table+[0]),
                     ([-1],table),([0],table[:127]+[65536]),([None],table)]:
        with rejects():
            a.b601_image(code,tbl)
    assert a.b601_image([65535]*128,[0]*128) == [65535]*128+[0]*128
    assert cmd(SDK/'pulse.ppe') == b'2111\n13ff\n0000\n'
    for name,size in [('spi_read',97),('spi_fast',99)]:
        src = PROGRAMS/(name+'.ppe')
        code = compile_code(src.read_text())
        assert len(code)==size
        raw = code+[0]*(128-size)+table
        args = [src,'--isa','b601','--table',PROGRAMS/'rom.hex']
        actual = cmd(*args)
        assert actual == (''.join(f'{w:04x}\n' for w in raw)).encode('ascii')
        path=root/(name+'.bin')
        cmd(*args,'--format','bin','-o',path)
        assert path.read_bytes()==struct.pack('<256H',*raw)
        crc = binascii.crc_hqx(struct.pack('>256H',*raw),65535)
        print('PASS',name,size,'words plus table, CRC',f'{crc:04x}')
        cmd(src,error=True)
        cmd(src,'--isa','v9','--table',PROGRAMS/'rom.hex',error=True)
        cmd(*args,'--format','bin',error=True)
        bad = root/'bad.hex'
        for content in ['zz','ff\n'*127,'ff\n'*129,'0\n'*127+'10000\n']:
            bad.write_text(content)
            cmd(src,'--isa','b601','--table',bad,error=True)
    print('PASS',counts)


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        test(Path(tmp))
