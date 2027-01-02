# SPDX-License-Identifier: Apache-2.0
"""Generate and measure a local ngspice experiment from tie_audit SPEF projections."""
from tie_audit import *
from concurrent.futures import ThreadPoolExecutor
import subprocess as sp
from itertools import product
import shutil, time, argparse

SCR=D/'scratch'
OSC=SCR/'osdi'
PVT={k:v[1:] for k,v in CORNERS.items()}
PVT.update(fs=(1.08,125),sf=(1.08,125))
MODELS=('psp103','psp103_nqs')

def compile_models():
    OSC.mkdir(parents=True,exist_ok=True)
    env=dict(os.environ,HOME=str(SCR),TMPDIR=str(SCR))
    for m in MODELS:
        sp.run([OV,'-D__NGSPICE__','-o',OSC/(m+'.osdi'),VA/(m+'.va')],env=env,cwd=OSC,check=True)
    obj={m:digest(OSC/(m+'.osdi')) for m in MODELS}
    save(SCR/'compiled.json',dict(osdi=obj,source=tech()['inputs']))
    return obj

def prep():
    if (SCR/'compiled.json').exists():
        meta=json.loads((SCR/'compiled.json').read_text())
        if meta['source']==tech()['inputs'] and all((OSC/(m+'.osdi')).is_file() and digest(OSC/(m+'.osdi'))==meta['osdi'][m] for m in MODELS):
            return meta['osdi']
    return compile_models()

def jobs(nets, mode):
    def make(d,corner,scenario,ramp=0,edge=0,amp=1,phase='high',count=None,step=0,matched=False):
        return dict(data=d,corner=corner,scenario=scenario,ramp=ramp,edge=edge,amp=amp,phase=phase,
                    count=count or d['row']['fanout'],step=step,matched=matched)
    for d in nets:
        reasons=d.get('reasons',[])
        if mode=='full':
            yield make(d,'ss','coupling',edge=20)
        if mode=='clocked' and 'SS_charge_fraction' in reasons:
            for c,offset in product(CORNERS,(-100,-50,0,50,100)):
                yield dict(**make(d,c,'capture',edge=20,phase='rise'),offset_ps=offset)
            for c in CORNERS:
                yield dict(**make(d,c,'capture_quiet',edge=20,phase='rise'),offset_ps=0)
        if mode=='guard' and 'ss_load_fF' in reasons:
            for c,ramp,guard in product(CORNERS,(.1,1,10),(0.,.025,.05,.1,.15,.2,.25,.3,.5,.8,1.,1.5,3.)):
                yield dict(**make(d,c,'startup',ramp=ramp),guard=guard)
        if mode=='primary':
            if 'ss_load_fF' in reasons:
                for c,ramp in product(CORNERS,(.1,1,10,100,1000,10000)):
                    yield make(d,c,'startup',ramp=ramp)
            for c in CORNERS:
                yield make(d,c,'coupling',edge=20)
            if 'SS_charge_fraction' in reasons:
                for c in CORNERS:
                    yield make(d,c,'coupling',edge=20,phase='low')
                    yield make(d,c,'coupling',edge=100)
                    yield make(d,c,'quiet',edge=20,amp=0)
                    yield make(d,c,'clamp',edge=20)
        if mode=='stress' and 'SS_charge_fraction' in reasons:
            for c in ('ss','tt','ff','fs','sf'):
                yield make(d,c,'coupling',edge=5)
                yield make(d,c,'coupling',edge=20,step=1)
                for multiple in (2,4):
                    yield make(d,c,'scaled_cc',edge=20,amp=multiple)
        if mode=='matched' and d['row']['fanout']==3 and 'SS_charge_fraction' in reasons:
            for c,k in product(CORNERS,(1,2,3)):
                for ramp in (.1,1,100):
                    yield make(d,c,'startup',ramp=ramp,count=k,matched=True)
                for phase in ('high','low'):
                    yield make(d,c,'coupling',edge=20,count=k,matched=True,phase=phase)
                yield make(d,c,'clamp',edge=20,count=k,matched=True)

def simulate(label,mode,num,j):
    data=j['data']; net=data['row']['net']
    c=j['corner'];scenario=j['scenario'];k=j['count']
    v,temp=PVT[c]
    loads=data['loads'][:k]
    ramp,edge=j['ramp'],j['edge']
    path=SCR/label/mode/str(num)
    path.mkdir(parents=True,exist_ok=True)
    wave=path/'wave.dat';wave.unlink(missing_ok=True)
    lines=[f'Local tie-high transient {label} {net} {scenario} {c}',
         f'.lib "{MOD}/cornerMOSlv.lib" mos_{c}',f'.include "{SPICE}"',
         f'.temp {temp}', '.option method=gear maxord=2 reltol=0.0003 vntol=1e-7 abstol=1e-13']
    startup=scenario=='startup'
    clamp=scenario=='clamp'
    if startup:
        t0=ramp+.5
        lines += [f'Vdd vdd 0 PWL(0 0 .5n 0 {t0:.8f}n {v})','Vagg agg 0 0']
        first=t0+j.get('guard',3)
        end=first+2+(.000397 if mode=='guard' else 0.)
        step=4 if mode=='guard' else min(2000,max(4,ramp*.5))
    else:
        t0=4 if j['phase']=='high' else 14
        if mode=='clocked':
            t0=21.025-edge*.0005+j['offset_ps']*.001
            lines.append(f'Vdata data 0 PWL(0 0 18n 0 18.05n {v})')
        first=1
        end=23 if clamp else t0+3
        if mode in ('stress','clocked'):end+=.000397
        step=j['step'] or (2 if edge<10 else 5)
        lines+=[f'Vdd vdd 0 {v}']
        if scenario in ('coupling','scaled_cc','capture'):
            lines.append(f'Vagg agg 0 PWL(0 {v} {t0}n {v} {t0+edge*.001:.6f}n 0)')
        else:lines.append(f'Vagg agg 0 {v}')
        if clamp:
            lines+=[f'Vctl ctl 0 PULSE(0 1 {t0}n 10p 10p 1n 40n)',
                    '.model fault sw(Ron=20 Roff=1e13 Vt=0.5 Vh=0.02)',
                    f'Sfault {loads[0]} 0 ctl 0 fault']
    lines += [f'Vclk clk 0 PULSE(0 {v} {first:.8f}n 50p 50p 9.95n 20n)',
              'Xtie src vdd 0 sg13cmos5l_tiehi']
    for i,(a,b,r) in enumerate(data['tree']):
        assert r>0
        lines.append(f'R{i} {a} {b} {r:.9g}')
    for key,z,factor in [('ground','0',1),('coupling','agg',j['amp'] if scenario=='scaled_cc' else 1)]:
        for node,cap in data[key].items():
            if cap>0:lines.append(f'C{key}{node} {node} {z} {cap*factor:.10g}f')
    d_in='data' if mode=='clocked' else 'vdd'
    for i,p in enumerate(loads):
        lines+=[f'Xff{i} q{i} clk {d_in} {p} vdd 0 {data["master"][p]}',f'Cq{i} q{i} 0 5f']
    probes=['vdd','src','clk',*loads,*[f'q{i}' for i in range(k)]]
    lines += [f'.tran {step:.8g}p {end:.8f}n 0 {step:.8g}p','.control',
          *[f'pre_osdi {OSC}/{m}.osdi' for m in MODELS],
          'set wr_singlescale','set wr_vecnames','set numdgt=11','run',
          'wrdata wave.dat '+' '.join('v('+n+')' for n in probes),'quit','.endc','.end']
    deck=path/'case.cir'
    deck.write_text('\n'.join(lines)+'\n')
    (path/'spinit').touch()
    env=dict(os.environ,HOME=str(path),SPICE_SCRIPTS=str(path),TMPDIR=str(path),OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1')
    with (path/'log').open('w') as log:
        p=sp.run([NG,'-b','-n','case.cir'],cwd=path,stdout=log,stderr=sp.STDOUT,env=env,timeout=180)
    txt=(path/'log').read_text()
    if p.returncode or not wave.exists() or re.search(r'(?i)error:|warning:|timestep too small|aborted|failed',txt):
        raise ValueError(f'Check {path} {p.returncode} '+txt[-250:])
    vals=[list(map(float,s.split())) for s in wave.read_text().splitlines()[1:] if s.strip()]
    assert abs(vals[-1][0]*1e9-end)<.001 and all(len(x)==4+2*k and all(map(math.isfinite,x)) for x in vals)
    times=[x[0]*1e9 for x in vals]
    rst=[min(x[4:4+k])/v for x in vals]
    q=[min(x[4+k:])/v for x in vals]
    def at(t):
        return min(range(len(times)),key=lambda i:abs(times[i]-t))
    def rise(thresh):
        for i in range(1,len(times)):
            a,b=rst[i-1],rst[i]
            if a<thresh<=b:
                return times[i-1]+(times[i]-times[i-1])*(thresh-a)/(b-a)
        raise ValueError('no crossing')
    def recovery(t,thr):
        window=[i for i,a in enumerate(times) if t-.0001<=a<=t+2.5]
        dipped=[i for i in window if rst[i]<thr]
        if not dipped:return 0.
        assert dipped[-1]<window[-1]
        return max(0,(times[dipped[-1]+1]-t)*1000)
    receiver=''
    if startup:
        t20,t50,t80,t90=map(rise,(.2,.5,.8,.9))
        settled_q=min(x for x,t in zip(q,times) if t>=first+1.5)
        preclk=min(x for x,t in zip(rst,times) if t>=first-.85)
        data_summary=dict(t20_80_ps=(t80-t20)*1000,t50_vs_rail50_ps=(t50-(.5+ramp/2))*1000,
               t90_after_rail_full_ps=(t90-t0)*1000,clock_minus_t90_ns=first-t90,start_min_rst_before_clk=preclk,
               min_rst_ratio='',recovery90_ps='',pre_q_ratio='',min_q_ratio='',low_q_count='',q_at_end_ratio=settled_q)
    else:
        indices=[i for i,t in enumerate(times) if t0-.0001<=t<t0+2.99]
        worst=min(indices,key=lambda i:rst[i])
        receiver=data['load_names'][loads[min(range(k),key=lambda i:vals[worst][4+i])]]
        low_count=sum(min(vals[u][4+k+i] for u in indices)<.5*v for i in range(k))
        data_summary=dict(t20_80_ps='',t50_vs_rail50_ps='',t90_after_rail_full_ps='',clock_minus_t90_ns='',start_min_rst_before_clk='',
               min_rst_ratio=rst[worst],recovery90_ps=recovery(t0,.9),pre_q_ratio=q[at(t0-.1)],
               min_q_ratio=min(q[i] for i in indices),low_q_count=low_count,q_at_end_ratio=q[-1])
    row=dict(index=num,net=net,simulated_loads=k,physical_loads=data['row']['fanout'],pvt=c,vdd_V=v,temp_C=temp,
            scenario=scenario,phase=j['phase'],ramp_ns=ramp,aggressor_edge_ps=edge,CC_multiplier=j['amp'] if scenario=='scaled_cc' else 1,
            matched=j['matched'],step_limit_ps=step,worst_pin=receiver,far_pin=data['load_names'][loads[0]],
            **{key:round(value,7) if isinstance(value,float) else value for key,value in data_summary.items()},
            deck_sha256=digest(deck),samples=len(vals))
    if mode=='clocked':
        row['offset_ps']=j['offset_ps']
        row['max_pre_Q_VDD']=round(max(vals[at(20)][4+k:])/v,7)
        row['minimum_Q_1p5ns_after_clock_VDD']=round(min(q[i] for i,t in enumerate(times) if t>=22.525),7)
        row['min_q_ratio']=row['low_q_count']=''
        row['pre_q_ratio']=row['max_pre_Q_VDD']
    if mode=='guard':row['delay_from_full_rail_to_clk_start_ns']=j['guard']
    save(path/'row.json',row)
    wave.unlink()
    return row

def batch(label,mode,workers):
    folder=D/'results'/label
    source=SCR/label/'all_rc.json' if mode=='full' else folder/'selected_rc.json'
    nets=json.loads(source.read_text())
    tests=list(jobs(nets,mode));rows=[]
    if not tests:return
    num=len(tests)
    print(label,mode,num,'start',flush=True)
    start=time.monotonic()
    with ThreadPoolExecutor(workers) as pool:
        runjobs=[pool.submit(simulate,label,mode,i,j) for i,j in enumerate(tests,1)]
        for i,task in enumerate(runjobs,1):
            rows.append(task.result())
            if i%25==0:print(label,mode,i,num,round(time.monotonic()-start,1),flush=True)
    table(folder/(mode+'.csv'),rows)
    print(label,mode,'complete',len(rows),round(time.monotonic()-start,1),flush=True)
if __name__=='__main__':
    assert __debug__
    p=argparse.ArgumentParser()
    p.add_argument('labels',nargs='+')
    p.add_argument('--workers',type=int,default=3)
    p.add_argument('--modes',default='primary,matched,stress')
    args=p.parse_args()
    os.nice(8)
    prep()
    for label in args.labels:
        assert re.fullmatch('[a-zA-Z0-9_-]+',label)
        save(D/'results'/label/'compiled.json',json.loads((SCR/'compiled.json').read_text()))
        for mode in args.modes.split(','):
            assert mode in ('primary','stress','matched','full','guard','clocked')
            batch(label,mode,args.workers)
