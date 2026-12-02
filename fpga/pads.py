"""Compare raw output data and OE on the same FPGA recorder edge."""
from extra import run_logged,observed
import time


def suite(c,num,expect_hold):
    b=c.b; rng=c.rng
    kinds=('end','fail','explicit','abort','park','clear','bad_window','checkpoint','reset','deselect')
    for k in kinds:
        patterns=[(15,15),(15,0),(15,5),(1,1),(2,2),(4,4),(8,8)]
        patterns+=[(rng.randrange(1,16),rng.randrange(16)) for _ in range(num)]
        for mask,value in patterns:
            value &= mask
            def run(info):
                # The isolated digital peer is a pull to the old driven value.
                # If data and OE change simultaneously, the synchronous sample
                # of the resolved pin alone cannot expose sub-cycle glitches.
                drive=0x2000|mask<<8|value<<4|mask
                new=(~value)&mask if k=='explicit' else 0
                release=0x2000|mask<<8|new<<4
                if k=='end': image=[drive,0x103f,0]
                elif k=='fail': image=[drive,0x103f,0xe000]
                elif k=='explicit': image=[drive,0x103f,release,0x1007,release,0]
                elif k=='checkpoint': image=[drive,0x11ff,0xe001,0x9001]
                else: image=[drive,0x9001]
                b.load(image); b.peer([],init=(0,0,value))
                dist=((1,90) if k=='reset' else (2,90) if k=='deselect' else (0,0))
                b.begin(0,dist)
                cmd={'abort':6,'park':11,'clear':1,'bad_window':10,'checkpoint':12}.get(k)
                if cmd is not None: b.words([b.frame(cmd)])
                time.sleep(.001)
                s,r,rows=observed(info,b)
                if k=='deselect': b.words([0x70000001])
                expected=0xa2 if k in ('end','explicit','checkpoint') else 0xa4 if k in ('fail','abort','bad_window') else 0xa0
                assert s==expected,(k,s,expected)
                transitions=[(p,rr) for p,rr in zip(rows,rows[1:]) if (p.oe&~rr.oe&mask)==mask]
                assert len(transitions)==1,(k,len(transitions))
                prev,drop=transitions[0]
                assert prev.val&mask==value and drop.pins&mask==value,(prev,drop,mask,value)
                held=(drop.val&mask)==value
                info.update(kind=k,image_words=image,mask=mask,value=value,old_oe=prev.oe,new_oe=drop.oe,
                            old_raw=prev.val,new_raw=drop.val,held=held,release_cycle=drop.t,
                            same_edge_raw_changes=(prev.val^drop.val)&mask)
                if k not in ('reset','deselect'):
                    assert drop.val&mask==(value if expect_hold else new),(k,mask,value,new,drop)
                    if expect_hold and value and k!='explicit':
                        next_clear=next(row.t for row in rows if row.t>drop.t and row.val&mask==0)
                        assert next_clear==drop.t+1,(next_clear,drop)
                        info['high_z_cleanup_clocks']=next_clear-drop.t
            run_logged(c,f'pad_release/{k}/{mask:x}/{value:x}',run)
    c.last_status=None
