"""Loadable TAP controller program families with Pause, Exit2 and short scans."""
from extra import run_logged,observed
from peers import TAP,byte
import time


def suite(c,num):
    from tools.resident import link
    b=c.b; rng=c.rng
    for i in range(24+num):
        initial=i%16; irn=1+rng.randrange(8); drn=1+rng.randrange(8)
        ir=rng.randrange(1<<irn); tx=rng.randrange(256); rx=rng.randrange(256)
        pause_at=[rng.randrange(irn),rng.randrange(drn)]
        stay=[rng.randrange(1,5),rng.randrange(1,5)]
        def run(info):
            text=[]; path=[]
            def tick(tms,stage=None):
                text.append(f'DRIVE 2, {2*tms}, 2')
                if stage: text.append('TXBIT 2, LSB')
                if stage=='dr':text.append('SAMPLE 3, LSB')
                text.append('CALL clock')
                path.append(tms)
            text.append('DRIVE 7, 2, 7')
            for _ in range(5): tick(1)
            for m in [0,1,1,0,0]: tick(m)
            def scan(n,tag,pause_index,count):
                for k in range(n):
                    last=k==n-1
                    if k==pause_index:
                        tick(1,tag) # Shift -> Exit1
                        tick(0)     # Exit1 -> Pause
                        for _ in range(count):tick(0)
                        tick(1)     # Pause -> Exit2
                        tick(int(last)) # Exit2 -> Shift, or Update if all bits sent
                    else:
                        tick(int(last),tag)
                        if last:tick(1)
            text.append(f'TXIMM {ir}')
            scan(irn,'ir',pause_at[0],stay[0])
            for m in [1,0,0]:tick(m)
            text.append('TXRELOAD')
            scan(drn,'dr',pause_at[1],stay[1]);tick(0)
            text+=['END','clock:','DRIVE 1,1,1','DELAY 24','DRIVE 1,0,1','DELAY 22','RET']
            words,_=link([('tap','\n'.join(text))])
            b.load(words,0); b.peer([],init=(0,0,0)); b.words([0xa0000001|initial<<4|rx<<8])
            b.begin(tx); time.sleep(.003); s,r,rows=observed(info,b)
            info.update(ir=ir,ir_bits=irn,dr_bits=drn,tx=tx,rx=rx,initial=initial,
                        pauses=pause_at,pause_lengths=stay,image_words=words)
            assert (s,r)==(0xa2,(rx&((1<<drn)-1))<<(8-drn)),(s,r)
            states=[]; t=initial; receive=[]
            for p,row in zip(rows,rows[1:]):
                if not(p.pins&1) and row.pins&1 and row.oe&1:
                    m=(row.pins>>1)&1
                    states.append((t,m))
                    if t==4:receive.append((row.pins>>3)&1)
                    t=TAP[t][m]
            assert [m for _,m in states]==path,states
            assert t==1 and all(st in [x for x,_ in states] for st in (6,7,13,14))
            assert byte(receive[-drn:],False)==rx&((1<<drn)-1)
            a,b1=b.page(4),b.page(6)
            actual=(a>>24&15,a>>16&255,a&255,b1>>24)
            expected=(1,len(path),(rx>>drn)|((tx&((1<<drn)-1))<<(8-drn)),(1>>irn)|(ir<<(8-irn)))
            assert actual==expected,(actual,expected)
            info.update(target_pages=[a,b1],tap_states=states)
            b.words([0xa0000000])
        run_logged(c,f'tap_pause/{initial}/ir{irn}/dr{drn}/p{pause_at[0]}-{pause_at[1]}',run)
    c.last_status=None
