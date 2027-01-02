"""Hypothetical variation of extracted parasitics only. No process-corner interpretation."""
import sys
from pathlib import Path
if not __debug__:
    raise SystemExit('Run with assertions enabled.')
sys.path.insert(0,str(Path(__file__).resolve().parent))
from sweep import *
def perturb(src,dst,factor):
    counts=[0,0,0];section=0
    with src.open() as fi,dst.open('x') as fo:
        for line in fi:
            if line.startswith('*'):section={'*CAP':1,'*RES':2}.get(line.strip(),0)
            if line.startswith('*D_NET ') or (section and not line.startswith('*') and line.strip()):
                prefix,last=line.rsplit(None,1)
                line=prefix+' '+format(float(last)*factor,'.12g')+'\n'
                counts[section]+=1
            fo.write(line)
    return counts
def main2(src,out):
    out.mkdir(parents=True,exist_ok=False)
    stage,=src.glob('runs/wokwi/*-openroad-rcx/nom/*.spef')
    metrics,net=prepare(src,out/'ref',PDK)
    v={n+('/X' if kind=='buf' else '/Y') for kind,n in re.findall(r'^\s*sg13cmos5l_(buf|inv)_\d+\s+(clkload\d+)\s*\(\.A\(\S+?\)\);',net,re.M)}
    base=sha(stage);values=[]
    slow=next(c for c in CORNERS if 'slow' in c)
    nominal=list(csv.DictReader((out.parent/'duty/summary.csv').open()))
    expected={int(v['high_pct']):float(v['setup_ns']) for v in nominal}
    assert len(expected)==11
    for pct in (0,1,2,5):
        dest=out/f'plus-{pct}';dest.mkdir()
        with tempfile.TemporaryDirectory(dir=out) as tmp:
            import shutil
            folder=Path(tmp)
            temp=folder/stage.relative_to(src);temp.parent.mkdir(parents=True)
            verilog,=src.glob('runs/wokwi/*-openroad-fillinsertion/*.nl.v')
            file=folder/verilog.relative_to(src);file.parent.mkdir(parents=True);shutil.copyfile(verilog,file)
            n=perturb(stage,temp,1+pct/100);assert min(n)>10000
            save(dest/'variant.json',dict(source=base,perturbed=sha(temp),counts_D_NET_CAP_RES=n,scale=1+pct/100))
            def runone(h):
                name=str(h)+'-'+slow
                shutil.copytree(out/'ref'/name,dest/name)
                replay(folder,dest,PDK,(h,slow))
                paths,sinks,pulse,nc,elec=getview(dest/name/'sta.log.gz',h,net,v)
                val,target,start=min((f,e,g) for e,(f,g) in paths['max','all'].items())
                return dict(add_R_pct=pct,add_C_pct=pct,high_pct=h,corner=slow,setup_ns=val,margin_to_goal_ps=round((val-2)*1000,3),endpoint=target,startpin=start)
            with ThreadPoolExecutor(2) as pool:values.extend(pool.map(runone,[45,55]))
            assert all(abs(values[i]['setup_ns']-expected[h])<=1.e-6 for i,h in enumerate([45,55]))
            table(out/'sensitivity.csv',values)
    assert sha(stage)==base
if __name__=='__main__':main2(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve())
