"""Independent R/C perturbation at both duty endpoints. Uncalibrated robustness comparison only."""
import sys
from pathlib import Path
if not __debug__:
    raise SystemExit('Run with assertions enabled.')
sys.path.insert(0,str(Path(__file__).resolve().parent))
from sweep import *
import itertools,shutil
def scale(src,dst,r,c):
    count=[0,0,0];section=0
    with src.open() as fi,dst.open('x') as fo:
        for line in fi:
            if line.startswith('*'):section={'*CAP':1,'*RES':2}.get(line.strip(),0)
            if line.startswith('*D_NET ') or (section and not line.startswith('*') and line.strip()):
                prefix,val=line.rsplit(None,1)
                line=prefix+' '+format(float(val)*(r if section==2 else c),'.12g')+'\n'
                count[section]+=1
            fo.write(line)
    assert min(count)>10000
    return count
def run(src,out):
    out.mkdir(exist_ok=False,parents=True)
    stage,=src.glob('runs/wokwi/*-openroad-rcx/nom/*.spef')
    netlist,=src.glob('runs/wokwi/*-openroad-fillinsertion/*.nl.v')
    metrics,net=prepare(src,out/'ref',PDK)
    dummy={k+('/X' if t=='buf' else '/Y') for t,k in re.findall(r'^\s*sg13cmos5l_(buf|inv)_\d+\s+(clkload\d+)\s*\(\.A\(\S+?\)\);',net,re.M)}
    original=sha(stage)
    data=[]
    def scores(file,h,c,r_pct,c_pct):
        paths,sinks,pulse,nc,elec=getview(file,h,net,dummy)
        setup,target,start=min((s,e,g) for e,(s,g) in paths['max','all'].items())
        hold,he,hs=min((s,e,g) for e,(s,g) in paths['min','all'].items())
        p,term,edge=min((sl,k,side) for (k,side),(sl,req,actual) in pulse.items())
        return dict(R_change_pct=r_pct,C_change_pct=c_pct,high_pct=h,corner=c,setup_ns=setup,setup_start=start,setup_end=target,
                    hold_ns=hold,hold_start=hs,hold_end=he,pulse_ns=p,pulse_term=term,pulse_edge=edge,clock_sinks=len(sinks),
                    unconnected_clock_loads=len(nc),**elec)
    views=list(itertools.product((45,55),CORNERS))
    for h,c in views:
        f=out.parent/'duty'/(str(h)+'-'+c)/'sta.log.gz'
        data.append(scores(f,h,c,0,0))
    for r,c in itertools.product((-5,5),repeat=2):
        dest=out/f'R{r:+d}_C{c:+d}';dest.mkdir()
        with tempfile.TemporaryDirectory(dir=out) as tmp:
            folder=Path(tmp)
            ff=folder/netlist.relative_to(src);ff.parent.mkdir(parents=True);shutil.copy2(netlist,ff)
            pp=folder/stage.relative_to(src);pp.parent.mkdir(parents=True)
            n=scale(stage,pp,1+r/100,1+c/100)
            save(dest/'variant.json',dict(source=original,resistance_change_pct=r,capacitance_change_pct=c,
                 D_NET_CAP_RES_counts=n,perturbed=sha(pp),netlist=sha(ff)))
            def replay_one(item):
                high,corner=item
                nm=str(high)+'-'+corner
                shutil.copytree(out/'ref'/nm,dest/nm)
                replay(folder,dest,PDK,item)
                return scores(dest/nm/'sta.log.gz',high,corner,r,c)
            with ThreadPoolExecutor(2) as pool:data.extend(pool.map(replay_one,views))
            rows=data[-len(views):]
            print('RC',r,c,'minima',*[min(rec[k] for rec in rows) for k in ('setup_ns','hold_ns','pulse_ns')],flush=True)
            table(out/'cross.csv',data)
    assert len(data)==30 and original==sha(stage)
    same=list(csv.DictReader((out.parent/'sensitivity/sensitivity.csv').open()))
    for entry in same:
        if int(entry['add_R_pct']) not in (0,5):continue
        accept,=[v for v in data if int(entry['add_R_pct'])==v['R_change_pct']==v['C_change_pct'] and
            entry['corner']==v['corner'] and int(entry['high_pct'])==v['high_pct']]
        assert abs(float(entry['setup_ns'])-accept['setup_ns'])<1.e-6
    keys=['setup_ns','hold_ns','pulse_ns','max_slew_slack','max_capacitance_slack','max_fanout_slack']
    worst={k:min(data,key=lambda t:t[k]) for k in keys}
    save(out/'worst.json',dict(samples=30,additional_views=24,all_nonnegative=all(worst[k][k]>=0 for k in keys),
            worst=worst,source_spef=original,netlist=sha(netlist),foundry_corner=False))
if __name__=='__main__':run(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve())
