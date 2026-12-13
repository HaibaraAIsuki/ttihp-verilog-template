"""Drive only TT pads. Check the controller's actual wire timing and UART reports."""
from images import build,here,out,root
import ctypes
import binascii
import hashlib
import json
import random
import subprocess as sp
import sys
seed=0xc10c
tick=ctypes.CDLL(str(out/'clocked.so')).tick
tick.argtypes=[ctypes.c_uint]*3
tick.restype=ctypes.c_uint
profiles={}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def boot(name,address):
    k=f'{name}_{address:x}'
    if k not in profiles:
        d=build(name,address)
        image=(d/'boot.bin').read_bytes()
        stream=b''.join(image[i:i+4][::-1] for i in range(0,4096,4))
        crc=binascii.crc_hqx(stream,65535)
        controls=[(128 if i<4096 else 144)|n for i,v in enumerate(stream+crc.to_bytes(2,'big')) for n in (v>>4,v&15)]
        profiles[k]=controls
    for val in (0,0,1,1,1,1):assert not tick(val,0,255)&0xff00
    for x in profiles[k]:
        status=tick(1,x,255)
        assert not status&0xff00
    assert status>>16==0x51 and tick(1,64,255)>>16==0xc0
    return k

def bits(v,n):return [v>>i&1 for i in range(n-1,-1,-1)]
def crc6(msg):
    x=msg<<6
    for i in range(23,5,-1):
        if (x>>i)&1:x^=0x43<<(i-6)
    return x^63

def trial(name,value,reason='normal',address=0,lag=3):
    profile=boot(name,address)
    enc=name in ('ssi','biss')
    quad=name=='qspi'
    swd=name=='swd'
    half=25 if quad else 50
    expect=[0,value>>8,value&255]
    request=[]
    initial=1 if enc else 0
    stop=0
    if name=='microwire':
        request=bits(0b110000000|address,9)
        data=[int(reason=='dummy')]+bits(value,16)
        if reason=='dummy':expect=[224]
        total=9 if reason=='dummy' else 25
    if quad:
        request=bits(0x6b,8)+bits(address,24)
        data=[value>>i&15 for i in (12,8,4,0)]
        total=44
    if name=='ssi':
        data=bits(value,16)+[0]
        total=17
    if name=='biss':
        payload=(value<<2)|{'warning':2,'error':1}.get(reason,3)
        msg=(payload<<6)|(crc6(payload)^int(reason=='crc'))
        data=[1,int(reason=='no_ack'),int(reason!='no_start'),0]+bits(msg,24)+[0]
        expect=[{'crc':227,'error':229,'warning':230}.get(reason,0),*msg.to_bytes(3,'big')]
        total=29
        if reason in ('no_ack','no_start'):
            total=2 if reason=='no_ack' else 3
            expect=[224]
    if swd:
        request=[1]*56+[0,0]+[1,0,1,0,0,1,0,1]
        ack={'wait':2,'fault':4}.get(reason,1)
        data=bits(ack,3)[::-1]
        if ack==1:data+=bits(value,32)[::-1]+[(value.bit_count()&1)^int(reason=='parity')]
        expect=[225 if reason=='parity' else 0,1,*value.to_bytes(4,'little')] if ack==1 else [224+ack,ack]
        total=67+len(data)+3
    if reason=='cut':stop={'ssi':8,'biss':14,'qspi':42,'swd':80,'microwire':17}[name]
    enabled=False;ended=False;rises=[];falls=[];origin=None;last=initial
    drive=0;external=255;update=None;report=[];begin=None;previous=0;prior=0
    mask=11 if name in ('qspi','microwire') else 3 if swd else 1
    select_start=None;select_end=None;was_selected=False
    for t in range(1,110001):
        # A driven pad reads back its own level. The peer only drives external
        # input pins. Never synthesize a private clock or chip select.
        p=(external&~previous)|(prior&previous)
        raw=tick(1,0,p)
        oe=(raw>>8)&255; outval=raw&255
        assert not (oe&drive),(name,'contention',len(rises),oe,drive)
        assert not (oe&~(mask|128))
        if oe&1:
            if not enabled:
                assert not ended
                enabled=True;origin=t
            clk=outval&1
            selected=not(outval&8) if quad else bool(outval&8) if name=='microwire' else True
            if quad or name=='microwire':
                assert oe&8
                if selected!=was_selected:
                    assert not clk
                    if selected:
                        assert select_start is None
                        select_start=t
                    else:
                        assert select_start is not None and select_end is None
                        select_end=t
                    was_selected=selected
                if selected and not clk and len(rises)>=len(request):assert not oe&2
                if quad and 32<=len(rises)<40:assert not drive

            if clk!=last:
                if clk:
                    assert selected
                    i=len(rises);rises.append(t)
                    if i:assert rises[-1]-rises[-2]==2*half,(name,i,rises[-1]-rises[-2])
                    if falls:assert t-falls[-1]==half,(name,'low',i,t-falls[-1])
                    if i<len(request):
                        assert oe&2 and (outval>>1)&1==request[i],(name,'request',i,outval)
                    if enc:
                        assert oe==1
                        update=(t+lag,2,data[i]<<1)
                    if name=='microwire' and i>=8:
                        if i>=9:assert not oe&2
                        update=(t+lag,4,data[i-8]<<2)
                    if quad and i>=32:assert oe==9
                    if swd and i>=66:
                        if i<68+len(data):assert oe==1,(i,oe)
                        else:assert oe==3 and outval==1
                    if stop and len(rises)==stop:
                        # Withhold every subsequent edge during a 32 us reset.
                        for _ in range(1600):assert tick(0,0,p)==0
                        return dict(profile=profile,case=reason,value=value,edges=len(rises),clocks=t,
                                    reset=True,reset_clocks=1600)
                else:
                    falls.append(t)
                    if rises:assert t-rises[-1]==half,(name,'high',len(rises),t-rises[-1])
                    i=len(rises)
                    if quad and 40<=i<44:
                        v=data[i-40]
                        update=(t+lag,0x36,((v&3)<<1)|((v&12)<<2))
                    if swd and 67<=i<67+len(data):
                        update=(t+lag,2,data[i-67]<<1)
                    elif swd and i==67+len(data):
                        drive=0;external=255
                last=clk
        elif enabled:
            enabled=False;ended=True
            if enc and reason not in ('no_ack','no_start'):
                assert t-rises[-1]>=1500 and falls[0]-origin>=1500
            if name=='microwire' and reason!='dummy':assert not prior&8
            if quad:assert prior&8
            drive=0;external=255
        if update and update[0]==t:
            _,drive,v=update;external=(255&~drive)|v;update=None
        if oe&128:
            assert ended and oe==128
            if begin is None:begin=t;byte=0
            dt=t-begin-2
            if dt>=0 and dt%434==217:
                k=dt//434
                if k==0:assert outval==0
                elif k<9:byte|=(outval>>7)<<(k-1)
                else:assert outval==128
        elif begin is not None:
            assert t-begin==4342
            report.append(byte);begin=None
        if ended and oe==0 and raw>>16==0xc1:break
        previous=oe;prior=outval
    else:raise AssertionError((name,'deadline',hex(raw),len(rises),report))
    assert len(rises)==total,(name,reason,len(rises),total)
    if (quad or name=='microwire') and reason!='dummy':
        assert rises[0]-select_start==half and select_end-falls[-1]>=half
    assert report==expect,(name,reason,report,expect)
    return dict(profile=profile,case=reason,value=value,address=address,lag=lag,edges=len(rises),clocks=t,uart=report)

def run(name):
    rng=random.Random(seed+['microwire','ssi','biss','swd','qspi'].index(name))
    top=0xffffffff if name=='swd' else 65535
    cases=[]
    for i in range(8):
        v=[0,top,0xaaaa,0x5555][i] if i<4 else rng.randint(0,top)
        maxaddr=63 if name=='microwire' else 0xfffff if name=='qspi' else 0
        a=[0,maxaddr][i] if i<2 else rng.randint(0,maxaddr)
        lag=[1,18][i] if i<2 else rng.randint(2,17)
        cases.append(trial(name,v,address=a,lag=lag))
    for problem in {'microwire':['dummy'],'biss':['no_ack','no_start','warning','error','crc'],
                    'swd':['wait','fault','parity']}.get(name,[])+['cut']:
        cases.append(trial(name,rng.randint(0,top),problem))
        cases.append(trial(name,rng.randint(0,top),'recovery'))
    print(name,len(cases),'PASS',flush=True)
    (out/f'{name}.json').write_text(json.dumps(cases,indent=2)+'\n')
if __name__=='__main__':
    sp.run(['sha256sum','-c',out/'rtl.sha256'],cwd=root,check=True)
    for proto in sys.argv[1:] or ['microwire','ssi','biss','swd','qspi']:run(proto)
