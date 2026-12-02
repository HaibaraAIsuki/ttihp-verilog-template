"""Real FPGA differential checks for input qualification and image sealing."""
import binascii
from extra import run_logged
from peers import drive,hold


def filter_suite(c,num):
    b=c.b
    for lane in range(4):
        mask=1<<lane
        for lvl in (0,1):
            for w in (1,2,3,4,5,9):
                for enable in (False,True):
                    idle=0 if lvl else mask
                    active=mask if lvl else 0
                    # WAIT -> END compares the post-synchronizer observation on
                    # every clock, independent of program branch timing.
                    image=[0x3000|(lane<<10)|(lvl<<9)|127,0]
                    code=[hold(24),drive(mask,active)]
                    if w>1: code+=[hold(w-1)]
                    code+=[drive(mask,idle),0]
                    expect=0xa4 if enable and w<4 else 0xa2
                    c.case(f'filter/lane{lane}/level{lvl}/width{w}/enabled{enable}',image,code,
                           od=mask<<4 if enable else 0,init=(mask,idle,idle),status=expect,
                           expected=0 if expect==0xa2 else None)
    # A filtered input is not permitted to change the independent lane's response.
    for lane in range(4):
        wanted=(lane+1)%4; m=1<<wanted
        c.case(f'filter/disabled_neighbor{wanted}/independent{lane}',
               [0x3000|(wanted<<10)|(1<<9)|127,0],
               [hold(20),drive(m,m),drive(m,0),0],od=(1<<lane)<<4,init=(m,0,0),expected=0)


def crc(image):
    return binascii.crc_hqx(bytes(b for w in image for b in (w>>8,w&255)),0xffff)


def seals(c,num,exhaustive=False):
    b=c.b; rng=c.rng
    image=[rng.randrange(65536) for _ in range(256)]
    image[:2]=[0,0x9000]; digest=crc(image)
    def corrupt(info,idx,bit):
        wrong=image[:]; wrong[idx]^=1<<bit
        # Keep immutable template data once in the seed record; all later
        # corrupt images follow exactly from the declared position/bit.
        info.update(word=idx,bit=bit,seed=c.seed,expected_crc=digest,actual_crc=crc(wrong))
        assert info['actual_crc']!=digest
        b.load(wrong)
        b.words([b.frame(13,digest)])
        assert b.status()==(0xa4,0) and not b.page(7)&0x8000
        b.words([b.frame(11),b.frame(5,256)])
        assert b.status()==(0xa4,0)
        info['after_bad_seal_and_park_start']=0xa4
    def valid(info):
        info.update(image_words=image,expected_crc=digest)
        b.load(image)
        b.words([b.frame(13,digest),b.frame(13,digest)])
        assert b.status()==(0xa0,0) and b.page(7)&0x8000
        b.words([b.frame(10,0),b.frame(5,256)])
        info['after_window_start']=list(b.status())
        assert info['after_window_start']==[0xa2,0],info['after_window_start']
        assert b.page(7)&0x8000
        b.words([b.frame(2,0)])
        assert b.status()==(0xa4,0)
        b.words([b.frame(11),b.frame(5,256)])
        assert b.status()==(0xa2,0)
    run_logged(c,'seal/positive/retain_after_park',valid)
    if exhaustive:
        indexes=range(256)
        for idx in indexes:
            for bit in range(16):
                run_logged(c,f'seal/flip/{idx}/{bit}',lambda info:corrupt(info,idx,bit))
    else:
        for bit in range(16+num):
            index=rng.choice([0,1,63,64,127,128,254,255,rng.randrange(256)])
            run_logged(c,f'seal/flip/{index}/{bit%16}',lambda info:corrupt(info,index,bit%16))
        for name,wr in [('truncated',image[:-1]),('duplicate',image[:128]+[image[127]]+image[129:]),
                        ('swapped',image[:20]+[image[21],image[20]]+image[22:])]:
            def damaged(info):
                info.update(kind=name,expected_crc=digest,actual_crc=crc(wr))
                assert crc(wr)!=digest
                b.load(wr);b.words([b.frame(13,digest)])
                assert b.status()==(0xa4,0)
            run_logged(c,f'seal/{name}',damaged)
    c.last_status=None
