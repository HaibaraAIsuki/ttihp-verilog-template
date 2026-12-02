"""Audit the routed two-stage reset chain using physical DEF and extracted STA.

Includes minimum-low-pulse Liberty characterization and reset assertion delay
under the project's timing constraints. These are digital project-pin values.
They exclude the carrier/pad ring and analog metastability.
"""
import argparse,hashlib,json,os,re,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
IMAGE='ghcr.io/librelane/librelane:3.1.0.dev4'
def require(b,s):
    if not b:raise ValueError(s)
def grab(s,pat):
    q=re.search(pat,s);require(q,pat);return q[1]
def inspect(physical,out):
    r=physical/'runs/wokwi'
    def_,= (r/'final/def').glob('*.def');net,=(r/'final/nl').glob('*.v')
    sdc,=(r/'final/sdc').glob('*.sdc');spef,=(r/'final/spef').rglob('*.spef')
    s=net.read_text();dd=def_.read_text();units=int(grab(dd,r'UNITS DISTANCE MICRONS (\d+)'))
    inst={}; fan={}
    for cell,name,ports in re.findall(r'\b(sg13cmos5l_\w+)\s+(\w+)\s+\(([^;]+?)\);',s,re.S):
        d={k:v.strip().lstrip('\\') for k,v in re.findall(r'\.(\w+)\(([^)]+)\)',ports)}
        inst[name]=(cell,d)
        for k,v in d.items():fan.setdefault(v,[]).append((name,k))
    stages=[]
    for n in ('release_pipe[0]','enabled'):
        found=[k for k,(cell,d) in inst.items() if d.get('Q')==n]
        require(len(found)==1,'ambiguous stage '+n);i=found[0];stages.append(i)
        require(inst[i][0]=='sg13cmos5l_dfrbpq_1','unexpected DFF')
    a,b=stages
    require(inst[a][1]['RESET_B']==inst[b][1]['RESET_B'],'different clear sources')
    stage_path=[];w=inst[a][1]['Q'];prev=(a,'Q')
    while True:
        use=[x for x in fan[w] if x!=prev];require(len(use)==1,f'unexpected fanout on {w} {use}')
        cell,pin=use[0]
        if cell==b and pin=='D':break
        kind,pins=inst[cell];require(pin=='A' and len(pins)==2 and ('dlygate' in kind or '_buf_' in kind),f'invalid stage path {cell} {kind}')
        stage_path.append((cell,kind));prev=(cell,'X');w=pins['X']
    coords={}
    for i in [a,*[x for x,y in stage_path],b]:
        pat=rf'- {i} \S+ [^;]*?\+ PLACED \( (\d+) (\d+) \)'
        q=re.search(pat,dd);require(q,i);coords[i]=[int(x)/units for x in q.groups()]
    dist=sum(abs(coords[a][k]-coords[b][k]) for k in (0,1))
    res=dict(route=physical.name,netlist_sha256=hashlib.sha256(net.read_bytes()).hexdigest(),
             spef_sha256=hashlib.sha256(spef.read_bytes()).hexdigest(),stages=stages,
             rst_net=inst[a][1]['RESET_B'],only_interstage_load_path=stage_path,
             placed_origins_um=coords,interstage_manhattan_um=round(dist,3),corners=[])
    for c in sorted(r.glob('*-openroad-stapostpnr/nom_*')):
        loc=out/c.name;loc.mkdir(parents=True,exist_ok=True)
        libs=re.findall(r"Reading cell library .*? at '([^']+)'", (c/'sta.log').read_text());require(len(libs)==3,'incomplete libs')
        lib,=[Path(f) for f in libs if 'stdcell' in Path(f).name]
        cell=lib.read_text().split('cell (sg13cmos5l_dfrbpq_1)',1)[1].split('cell (sg13cmos5l_dfrbpq_2)',1)[0]
        block=cell.split('pin (RESET_B)',1)[1].split('timing_type : min_pulse_width;',1)[1].split('internal_power',1)[0]
        axis=[float(x) for x in grab(block,r'index_1\s*\("([^"]+)').split(',')]
        values=[float(x) for x in grab(block,r'values\s*\(\s*\\?\s*"([^"]+)').split(',')]
        require(len(axis)==len(values) and len(axis)>=2,'bad min-pulse table')
        t='\n'.join(f'read_liberty {{{l}}}' for l in libs)+f'\nread_verilog {{{net}}}\nlink_design tt_um_haibara_ppe1\nread_sdc {{{sdc}}}\nread_spef {{{spef}}}\nset_propagated_clock [get_clocks clk]\nset sta_report_default_digits 8\n'
        def report(name,cmd):return f'{cmd} > {{{loc}/{name}.rpt}}\n'
        for phase in ('min','max'):
            t+=report('stage_'+phase,f'report_checks -path_delay {phase} -from [get_pins {a}/CLK] -to [get_pins {b}/D] -format full_clock_expanded -digits 8')
            for i in stages:
                for raw in ('ena','rst_n'):
                    t+=report(f'recover_{raw}_{i}_{phase}',f'report_checks -path_delay {phase} -from [get_ports {raw}] -to [get_pins {i}/RESET_B] -format full_clock_expanded -digits 8')
        for i in stages:t+=f'puts SLEW_BEGIN_{i}\nreport_slews [get_pins {i}/RESET_B]\nputs SLEW_END_{i}\n'
        for phase in ('min','max'):
            for raw in ('ena','rst_n'):
                for lane in range(4):
                    t+=report(f'oe_{raw}_{lane}_{phase}',f'report_checks -path_delay {phase} -from [get_ports {raw}] -fall_to [get_ports {{uio_oe[{lane}]}}] -format full_clock_expanded -digits 8')
        # Arrival at an asynchronous *assertion* is not a timing-check
        # endpoint. Hold the other independent raw control high and inspect
        # OpenSTA's actual arrivals relative to the selected project pin.
        for raw,other in [('ena','rst_n'),('rst_n','ena')]:
            t+=f'set_case_analysis 1 [get_ports {other}]\n'
            for label,pin in [(i,f'[get_pins {i}/RESET_B]') for i in stages]+[('input',f'[get_ports {raw}]')]:
                t+=f'puts ARRIVAL_BEGIN_{raw}_{label}\nreport_arrival {pin}\nputs ARRIVAL_END_{raw}_{label}\n'
            t+=f'unset_case_analysis [get_ports {other}]\n'
        t+='exit\n';(loc/'query.tcl').write_text(t)
        with (loc/'sta.log').open('w') as f:subprocess.run(['docker','run','--rm','--network','none','-u',str(os.getuid()),'-v',f'{ROOT}:{ROOT}:rw','-w',str(ROOT),IMAGE,'sta','-no_splash','-exit',loc/'query.tcl'],stdout=f,stderr=subprocess.STDOUT,check=True)
        log=(loc/'sta.log').read_text();require(not re.search(r'^(?:Error|Warning):',log,re.M),log)
        rr=dict(corner=c.name,pulse_fall_slew_ns=axis,pulse_min_low_ns=values,stage={},raw={})
        def report_num(label,what):
            val=(loc/(label+'.rpt')).read_text()
            return float(grab(val,r'(?m)^\s*([-0-9.]+)\s+'+what))
        def interp(x):
            require(axis[0]<=x<=axis[-1],f'slew outside characterized range {x}')
            j=next(i for i in range(1,len(axis)) if x<=axis[i])
            return values[j-1]+(values[j]-values[j-1])*(x-axis[j-1])/(axis[j]-axis[j-1])
        def arrivals(raw,label):
            chunk=log.split(f'ARRIVAL_BEGIN_{raw}_{label}\n',1)[1].split('ARRIVAL_END_',1)[0]
            match=re.search(r' r ([\d.]+):([\d.]+) f ([\d.]+):([\d.]+)',chunk)
            require(match,chunk);return [float(x) for x in match.groups()]
        for phase in ('min','max'):
            rr['stage']['hold_slack_ns' if phase=='min' else 'setup_slack_ns']=report_num('stage_'+phase,r'slack \(MET\)')
        for raw in ('ena','rst_n'):
            pin=arrivals(raw,'input');rec=dict(stages={},oe_fall_max_ns=[])
            for lane in range(4):
                lab=f'oe_{raw}_{lane}_max';rv=(loc/(lab+'.rpt')).read_text()
                external=float(grab(rv,r'(?m)^\s*[-0-9.]+\s+([-0-9.]+) [\^v] input external delay'))
                rec['oe_fall_max_ns'].append(round(report_num(lab,'data arrival time')-external,9))
            for i in stages:
                x=arrivals(raw,i); v=re.search(r'/RESET_B \^ [\d.]+:[\d.]+ v [\d.]+:([\d.]+)',log.split('SLEW_BEGIN_'+i,1)[1].split('SLEW_END_',1)[0])
                require(v,'no fall slew');slew=float(v[1]);low=interp(slew)
                fall_max=x[3]-pin[2];rise_min=x[0]-pin[1]
                rec['stages'][i]=dict(reset_pin_max_fall_slew_ns=slew,liberty_min_low_ns=round(low,9),
                    reset_fall_max_ns=round(fall_max,9),reset_rise_min_ns=round(rise_min,9),
                    calculated_min_project_pin_low_ns=round(max(0,low+fall_max-rise_min),9),
                    constrained_recovery_slack_ns=report_num(f'recover_{raw}_{i}_max',r'slack \(MET\)'),
                    constrained_removal_slack_ns=report_num(f'recover_{raw}_{i}_min',r'slack \(MET\)'))
            rr['raw'][raw]=rec
        res['corners'].append(rr)
    require(len(res['corners'])==3,'3 corners necessary')
    (out/'route.json').write_text(json.dumps(res,indent=2)+'\n');print(json.dumps(res))
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('physical',type=Path);p.add_argument('out',type=Path);a=p.parse_args();inspect(a.physical.resolve(),a.out.resolve())
