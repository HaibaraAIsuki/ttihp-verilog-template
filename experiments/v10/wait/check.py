#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Compare stress and wait firmware on the ACZ702 and audit the repeated captures."""
import argparse
from collections import Counter
import itertools
import json
import lzma
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[3]
TOOLS=ROOT/'verification/v10/performance'
sys.path.insert(0,str(TOOLS))
import check as performance

DATA=ROOT/'evidence/v10/performance'
WAIT=runpy.run_path(str(ROOT/'programs/v10/wait.py'))
CASES=('all555','all625fail','reserve','skew625fail')
BITS=['a61f02ffc68461b4b93f43320b344d2fff19d02f57909be606c48ae84fc576bb',
 'bfebc5ec74de90cfcdf67fec73b10b4ee758d2ffb1b1797110fff856c25c33a8']
INIT={'old': '8dbb14a750e7bca0fd4d359e104d34986c0be0f744d18172816ac58e86157db7',
 'new': '2546f2e8f24157b468cc56915ec2da86b4313a670e180c243e5401fe7731b8f6',
 'changed': ['BRAM_R_X25Y65.RAMB18_Y0.INIT_00[255:0]',
             'BRAM_R_X25Y55.RAMB18_Y1.INIT_29[255:0]',
             'BRAM_R_X25Y55.RAMB18_Y1.INIT_2A[255:0]',
             'BRAM_R_X25Y55.RAMB18_Y1.INIT_2B[255:0]',
             'BRAM_R_X25Y55.RAMB18_Y1.INITP_05[255:0]']}
EXPECTED={'paired': {'counts': {'identical': 155, 'capture': 2, 'corners': 19, 'grid': 12, 'smoke': 1},
            'masks': {'capture': 2, 'corners': 3, 'grid': 3, 'smoke': 2},
            'offsets': {96: 4,
                        97: 4,
                        98: 4,
                        99: 4,
                        136: 9,
                        160: 33,
                        161: 33,
                        162: 34,
                        163: 33},
            'pad': {'mem_all625fail': {'count': 99, 'mask': 2},
                    'mem_skew625fail': {'count': 42, 'mask': 2}}},
 'repeats': {'fast': {'all555': {'distinct': 1,
                                 'low': 0,
                                 'high': 0,
                                 'mask': 0,
                                 'against_stress': [0, 0, 0, 0, 0, 0, 0, 0]},
                      'all625fail': {'distinct': 8,
                                     'low': 69,
                                     'high': 95,
                                     'mask': 2,
                                     'against_stress': [2, 2, 2, 2, 2, 2, 2, 2]},
                      'reserve': {'distinct': 1,
                                  'low': 0,
                                  'high': 0,
                                  'mask': 0,
                                  'against_stress': [0, 0, 0, 0, 0, 0, 0, 0]},
                      'skew625fail': {'distinct': 8,
                                      'low': 9,
                                      'high': 28,
                                      'mask': 2,
                                      'against_stress': [2, 2, 2, 2, 2, 2, 2, 2]}},
             'quiet': {'all555': {'distinct': 1,
                                  'low': 0,
                                  'high': 0,
                                  'mask': 0,
                                  'against_stress': [0, 0, 0, 0, 0, 0, 0, 0]},
                       'all625fail': {'distinct': 8,
                                      'low': 65,
                                      'high': 114,
                                      'mask': 2,
                                      'against_stress': [2, 2, 2, 2, 2, 2, 2, 2]},
                       'reserve': {'distinct': 1,
                                   'low': 0,
                                   'high': 0,
                                   'mask': 0,
                                   'against_stress': [0, 0, 0, 0, 0, 0, 0, 0]},
                       'skew625fail': {'distinct': 8,
                                       'low': 12,
                                       'high': 32,
                                       'mask': 2,
                                       'against_stress': [2, 2, 2, 2, 2, 2, 2, 2]}}}}
ARCHIVE={'full/measurements.json': '6bb04cf7358018ec5116e74357c3671dcf5558dd7683eafaa25badd82a886704',
 'full/pad.xz': '1b20dd249d05ab6b1970681e91ed4b69c81388b586cfe9a1719c967859f9f003',
 'full/simulation.xz': '07cc78e8fdac7930c7bab3ebffe8cdda6685a246ab865cca53b1ebe3fbb84d75',
 'wait/full/measurements.json': '674d4f6d5039901ad9e1b22d95859c87d679c1a263c1ab97fa0dd32fa8afe28c',
 'wait/full/pad.xz': 'dcbf41f1f799c7055e32a4ab79e905883edba63a47603ee2b6a5ced1afb62c74',
 'wait/full/simulation.xz': '07cc78e8fdac7930c7bab3ebffe8cdda6685a246ab865cca53b1ebe3fbb84d75',
 'wait/init.json': 'f70e71d81a15730756817c11768a2ad395c2bb9e52c8b7be76841f01a3cbab2f',
 'wait/repeats/fast/measurements.json': 'e36c25ff6154ef61f2c167c8d9f2a1c5bbf6a761c3fd2e1aa95192635ce11f0b',
 'wait/repeats/fast/pad.xz': 'a20157463cf235b2b7a92276d872d5fbdaac584655b473e105cdabc9684e5544',
 'wait/repeats/quiet/measurements.json': '7267737db445590749b65db928db7d430a0f380bedc26452c6a41136260f2eae',
 'wait/repeats/quiet/pad.xz': 'cf947f34545c5fcd074a4b18cbb3d2d31ef552a237b542cefd6f8dbe6cfef71e'}


def load(path):
    return json.loads((path/'measurements.json').read_bytes())


def diff(x,y):
    return [i for i,(a,b) in enumerate(zip(x,y,strict=True)) if a!=b]


def pad_mask(a,b):
    return sum(1<<i for i in range(4) if a[i::4]!=b[i::4])


def inspect(reference,candidate,category):
    # Each lane occupies 64 bytes after the 64-byte header. Only the
    # pad error count and signature can vary on an existing failure.
    assert reference[1]==candidate[1]
    a,b=[bytes.fromhex(r[2]) for r in (reference,candidate)]
    changed=diff(a,b)
    if category=='smoke' and reference[0]=='fast' and BITS[0]=='a61f02ffc68461b4b93f43320b344d2fff19d02f57909be606c48ae84fc576bb':
        # Only the deliberate 4+4 overspeed control changed between G1
        # images. Pin the measured reports as well as the common RTL oracle.
        assert candidate[0]=='fast' and reference[1]=='5d20000700200044002000440020004400200044'
        assert len(reference)==len(candidate)==5 and reference[4]==candidate[4]
        model=bytes.fromhex(reference[4])
        assert [performance.sha(x) for x in (a,b,model)]==[
            'b127602f261b803116bc6b897fb3a91daad065b1286ab5d485c489248e3f510c',
            '7678ef050e1600abc4feb28fa08c778085fb7e8a2160163d179712422a4213b2',
            '27ec70b0de5d58acb3e475591ccdc842daa04b5d0ca0473f3946780e2e02b808']
        assert changed==[162] and (a[162],b[162])==(0x6d,0x6f)
        assert diff(a,model)==diff(b,model)==[160,161,162,163,172]
        assert a[172]==b[172]==0xc1 and model[172]==0x41
        for x in (a,b,model):
            word=lambda n:int.from_bytes(x[n:n+4],'little')
            assert word(8)==word(24)==word(28)==128
            assert word(132)==word(136)==126
        return 2,changed
    mask=0
    if changed:
        assert category in ('grid','corners','capture','repeated'),candidate[0]
        assert all(int.from_bytes(x[24:28],'little')>0 for x in (a,b))
        assert not performance.unpack(reference[1])[2]
        for n in changed:
            assert n>=64 and (n-64)%64 in (8,9,10,11,32,33,34,35), (candidate[0],n)
            lane=(n-64)//64
            base=64+64*lane
            assert all(int.from_bytes(x[base:base+4],'little')>0 for x in (a,b))
            assert a[base+32:base+36]!=b[base+32:base+36],(candidate[0],lane)
            mask|=1<<lane
    return mask,changed


def captures(path,rows):
    data=lzma.decompress((path/'pad.xz').read_bytes())
    assert len(data)==65536*len(rows)
    for i,row in enumerate(rows):
        block=data[65536*i:65536*(i+1)]
        assert performance.sha(block)==row[4]
        yield block


def repeats(baseline,modified):
    ref={r[0][4:]:(r,b) for r,b in zip(baseline['sets']['capture'],
             captures(DATA/'full',baseline['sets']['capture']),strict=True)}
    results={}
    for book,mode in ((baseline,'fast'),(modified,'quiet')):
        directory=DATA/'wait/repeats'/mode
        repeat=load(directory)
        rows=repeat.pop('sets')
        assert repeat=={k:v for k,v in book.items() if k!='sets'}
        assert list(rows)==['repeated']
        rows=rows['repeated']
        names=[f'mem_r{i}_{c}' for i in range(8) for c in CASES[i%4:]+CASES[:i%4]]
        assert [r[0] for r in rows]==names
        data={key:[] for key in CASES}
        masks={key:[] for key in CASES}
        for row,block in zip(rows,captures(directory,rows),strict=True):
            case=row[0].split('_',2)[2]
            original,raw=ref[case]
            assert len(row)==5 and len(row[3])==7
            report=performance.decode(*row[:4])
            performance.check_capture(block,report)
            mask,_=inspect(original,row,'repeated')
            assert mask==pad_mask(block,raw),row[0]
            if case.endswith('fail'):
                assert report['bad_groups']==report['groups']
            else:
                assert block==raw and not report['bad_groups'] and not mask
            data[case].append(block)
            masks[case].append(mask)
        cases={}
        for case,blocks in data.items():
            pairs=list(itertools.combinations(blocks,2))
            differences=[len(diff(a,b)) for a,b in pairs]
            assert len(differences)==28
            changed=0
            for a,b in pairs:
                changed|=pad_mask(a,b)
            distinct=len(set(blocks))
            if not case.endswith('fail'):
                assert distinct==1 and not changed
            cases[case]=dict(distinct=distinct,low=min(differences),high=max(differences),
                             mask=changed,against_stress=masks[case])
            print(mode,case,'within-image pairwise pad differences',min(differences),max(differences),
                  'distinct',distinct,'lane mask',hex(changed))
        results[mode]=cases
    print('PASS 64 repeat reports, 4194304 pad bytes, two nominal and two overspeed stimuli')
    return results


def compare(before,after):
    sets=Counter()
    offsets=Counter()
    masks={}
    report_masks={}
    assert set(before['sets'])==set(after['sets'])
    assert len(before['sets'])==17 and sum(map(len,before['sets'].values()))==189
    commands={k:[r[:2] for r in rows] for k,rows in before['sets'].items()}
    digest=performance.sha(json.dumps(commands,sort_keys=True).encode())
    assert digest=='287ee574403b859c8c8111680264eac8cee05b89ff5b216526f039a7593572e2'
    for key,records in before['sets'].items():
        for a,b in zip(records,after['sets'][key],strict=True):
            assert a[0]==b[0] and len(a[3])==len(b[3])==7
            mask,changed=inspect(a,b,key)
            sets[key if changed else 'identical']+=1
            if key!='capture':
                assert a[4:]==b[4:]
            if changed:
                offsets.update(changed)
                masks[key]=masks.get(key,0)|mask
                report_masks[key,a[0]]=mask
    a,b=before['sets']['capture'],after['sets']['capture']
    assert len(a)==len(b)==10
    mismatches={}
    for r,x,y in zip(a,captures(DATA/'full',a),captures(DATA/'wait/full',b),strict=True):
        mask=pad_mask(x,y)
        assert mask==report_masks.get(('capture',r[0]),0)
        if mask:
            assert r[0].endswith('fail')
            mismatches[r[0]]=dict(count=len(diff(x,y)),mask=mask)
    if BITS[0]=='a61f02ffc68461b4b93f43320b344d2fff19d02f57909be606c48ae84fc576bb':
        assert sets==dict(identical=155,smoke=1,grid=12,corners=19,capture=2)
        assert offsets=={96:4,97:4,98:4,99:4,136:9,160:33,161:33,162:34,163:33}
        assert masks==dict(capture=2,corners=3,grid=3,smoke=2)
        assert {k for k,v in report_masks.items() if v==3}=={
            ('corners','c2_6'),('corners','c2_7'),('corners','c4_2'),('grid','l4h3')}
        assert set(report_masks.values())=={2,3}
        assert mismatches==dict(mem_all625fail=dict(count=99,mask=2),mem_skew625fail=dict(count=42,mask=2))
    print('PASS 189 FPGA report pairs',dict(sets),'pad differences',mismatches)
    for key,want in [('peak',12079595520),('reserve',13153337344)]:
        for book in (before,after):
            data=[record for i in range(4) for record in book['sets'][key+str(i)]]
            assert len(data)==16
            for idx,record in enumerate(data):
                row=performance.decode(*record[:4])
                assert row['name']==key+str(idx) and not row['inject']
                assert row['groups']==row['overlap']==2**21 and not row['bad_groups']
                assert row['conservative_bad']==(2**21 if key=='peak' else 0)
                assert all((lane['low'],lane['high'],lane['fraction'])==
                           (5 if key=='peak' else 6,4,0) for lane in row['lanes'])
            rows=[bytes.fromhex(r[2]) for r in data]
            groups=sum(int.from_bytes(r[8:12],'little') for r in rows)
            cycles=sum(int.from_bytes(r[20:24],'little') for r in rows)
            assert groups==16*2**21 and cycles==want
            assert all(r[24:28]==bytes(4) for r in rows)
        print(key,4*groups,'bytes',cycles,'ticks',round(4*groups*50000000/cycles,3),'bytes/s')
    return dict(counts=dict(sets),masks=masks,offsets=dict(sorted(offsets.items())),pad=mismatches)


def review(simulate):
    original=DATA/'full'
    modified=DATA/'wait/full'
    before=load(original)
    after=load(modified)
    assert before['boot_sha256']==WAIT['BASE'] and after['boot_sha256']==WAIT['BOOT']
    for key in ('board','clock_hz','rtl','wrapper_sha256','routed_estimate_MHz'):
        assert before[key]==after[key]
    assert before['board']=='ACZ702' and before['clock_hz']==50000000
    assert [b['bit_sha256'] for b in (before,after)]==BITS
    assert float(after['routed_estimate_MHz'])>=50
    init=json.loads((DATA/'wait/init.json').read_bytes())
    assert init==INIT and init['old']!=init['new'] and len(init['changed'])==5
    with tempfile.TemporaryDirectory() as tmpdir:
        temp=Path(tmpdir)
        if simulate:
            WAIT['make'](temp/'images/fast')
        performance.mode='full'
        performance.oracle=temp/'oracle'
        subprocess.run(['cc','-O3','-Wall','-Werror',TOOLS/'oracle.c','-o',performance.oracle],check=True)
        for source,rerun in ((original,False),(modified,simulate)):
            performance.ARCHIVE=source.parent
            performance.read_mode(temp,None,rerun)
        return dict(paired=compare(before,after),repeats=repeats(before,after))


def main():
    if not __debug__:
        raise SystemExit('Enable assertions.')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--simulate',action='store_true')
    args=parser.parse_args()
    observations=review(args.simulate)
    assert observations==EXPECTED,observations
    for name,digest in ARCHIVE.items():
        assert performance.sha((DATA/name).read_bytes())==digest,name
    print('PASS exact reports, byte offsets, pad masks, repeat ranges and archived digests')


if __name__=='__main__':
    main()
