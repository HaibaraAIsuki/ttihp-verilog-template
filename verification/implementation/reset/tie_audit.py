# SPDX-License-Identifier: Apache-2.0
"""Extract the complete set of static RESET_B nets for this project, checking against the hardening netlist."""
import os, re, sys, hashlib, json, math, csv
from collections import defaultdict, Counter
from pathlib import Path
from statistics import median
HERE=Path(__file__).resolve().parent
D=Path(os.environ['RESET_WORK']).resolve()
if D==HERE or HERE in D.parents:
    raise ValueError("Use a separate work directory.")
NG=Path(os.environ['NGSPICE_BIN']).resolve()
OV=Path(os.environ['OPENVAF_BIN']).resolve()
PDK_VER='e73adb4045731ddec21634146d536380057f6a26'
PDK=Path(os.environ['PDK_ROOT']).resolve()/'ihp-sg13cmos5l'
LIB=PDK/'libs.ref/sg13cmos5l_stdcell'
SPICE=LIB/'spice/sg13cmos5l_stdcell.spice'
MOD=PDK/'libs.tech/ngspice/models'
VA=PDK/'libs.tech/verilog-a/psp103'
CORNERS={'ss':('slow_1p08V_125C',1.08,125),'tt':('typ_1p20V_25C',1.20,25),'ff':('fast_1p32V_m40C',1.32,-40)}
CORNER_CAP={}
MASTERS=('sg13cmos5l_dfrbpq_1','sg13cmos5l_dfrbpq_2')
TOP='tt_um_haibara_ppe1_cplus'
def digest(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def save(p,data):
    p.parent.mkdir(exist_ok=True,parents=True)
    p.write_text(json.dumps(data,sort_keys=True,indent=2)+'\n')
def table(p,rows):
    p.parent.mkdir(exist_ok=True,parents=True)
    with p.open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]))
        writer.writeheader();writer.writerows(rows)
def find(pattern,s):
    m=re.search(pattern,s,re.M|re.S)
    assert m,pattern
    return m[1]
def tech():
    files=[NG,OV,SPICE,*(MOD/n for n in ('sg13g2_moslv_mod.lib','sg13g2_moslv_parm.lib','cornerMOSlv.lib'))]
    files+=sorted(f for f in VA.iterdir() if f.suffix in ('.include','.va'))
    evidence={}
    for corner,(name,v,t) in CORNERS.items():
        lib=LIB/'lib'/f'sg13cmos5l_stdcell_{name}.lib'
        files.append(lib);text=lib.read_text()
        assert 'capacitive_load_unit (1,pf);' in text
        tie=find(r'^  cell \(sg13cmos5l_tiehi\) \{(.*?)^  \}',text)
        CORNER_CAP[corner]={}
        evidence[corner]={}
        for master in MASTERS:
            ff=find(r'^  cell \('+master+r'\) \{(.*?)^  \}',text)
            assert 'function : "1";' in tie and 'clear : "!RESET_B";' in ff
            pin=find(r'^    pin \(RESET_B\) \{(.*?)^    \}',ff)
            assert 'direction : "input";' in pin
            def val(p):
                return float(find(r'^      '+p+r' : (\S+);',pin))
            def bounds(typ):
                tt=find('timing_type : '+typ+';(.*?)^      }',pin)
                values=[float(x) for x in re.findall(r'-?\d+(?:\.\d+)?(?:e-?\d+)?',find(r'values \((.*?)\);',tt))]
                return [min(values),max(values)]
            CORNER_CAP[corner][master]=val('capacitance')*1000
            evidence[corner][master]=dict(mos='mos_'+corner,voltage=v,temp_C=t,reset_cap_fF=CORNER_CAP[corner][master],
                max_transition_ns=val('max_transition'),recovery_ns=bounds('recovery_rising'),removal_ns=bounds('removal_rising'),
                min_pulse_table_ns=bounds('min_pulse_width'),tie_output_cap_limit_pF=re.findall(r'^      max_capacitance : (\S+);',tie,re.M))
    return dict(pdk=PDK_VER,inputs={p.name:digest(p) for p in files},lib=evidence)

def extracted(name,body,mapping):
    head,rc=body.split('*CAP\n')
    rows=head.splitlines()
    total=float(rows[0].split()[-1])*1000
    refs=[row.split() for row in rows[2:]]
    assert all(len(a)==5 and a[0]=='*I' for a in refs)
    driver,=[r[1] for r in refs if r[4]=='sg13cmos5l_tiehi' and r[1].endswith(':L_HI') and r[2]=='O']
    loads=[r[1] for r in refs if r[4] in MASTERS and r[1].endswith(':RESET_B') and r[2]=='I']
    assert 1<=len(loads)<=3 and len(loads)+1==len(refs),(name,refs)
    cap,res=rc.split('*RES\n')
    nodes={driver:'src'}
    def node(n):
        if n not in nodes:nodes[n]='p'+str(len(nodes))
        return nodes[n]
    tree=defaultdict(dict);rs=[]
    for x in res.strip().splitlines():
        i,a,b,r=x.split()
        a,b=node(a),node(b);r=float(r)
        assert a!=b and b not in tree[a] and r>=0
        tree[a][b]=r;tree[b][a]=r
        rs.append([a,b,r])
    assert len(rs)+1==len(nodes),(name,len(rs),len(nodes))
    assert all(a in nodes for a in loads)
    cg=defaultdict(float);cc=defaultdict(float);aggressors=defaultdict(float)
    for x in cap.strip().splitlines():
        i,*p,value=x.split()
        val=float(value)*1000
        assert val>=0
        if len(p)==1:
            cg[nodes[p[0]]]+=val
        else:
            a,b=p
            if val==0:continue
            if b in nodes:a,b=b,a
            assert a in nodes and b not in nodes,(name,a,b)
            cc[nodes[a]]+=val
            aggressors[b]+=val
    c0,cm=sum(cg.values()),sum(cc.values())
    assert abs(total-c0-cm)<max(.0002,total*.00005),(name,total,c0,cm)
    root='src'
    parent={root:None};radius={root:0.}
    order=[root]
    for a in order:
        for b,r in tree[a].items():
            if b==parent[a]:continue
            assert b not in parent
            parent[b]=a;radius[b]=radius[a]+r;order.append(b)
    assert len(order)==len(nodes)
    load_dict={nodes[a]:mapping[a.split(':')[0]] for a in loads}
    master={nodes[r[1]]:r[4] for r in refs if r[1] in loads}
    assert master.keys()==load_dict.keys()
    stats={}
    for corner,cin in CORNER_CAP.items():
        downstream={a:cg.get(a,0)+cc.get(a,0)+(cin[master[a]] if a in load_dict else 0.) for a in order}
        for a in order[:0:-1]:
            downstream[parent[a]]+=downstream[a]
        tau={root:0.}
        for a in order[1:]:
            b=parent[a]
            tau[a]=tau[b]+tree[a][b]*downstream[a]/1000
        stats[corner+'_tau_ps']=round(max(tau[a] for a in load_dict),6)
        stats[corner+'_load_fF']=round(downstream[root],6)
    sorted_loads=sorted(load_dict,key=lambda a:(-radius[a],a))
    assert len({load_dict[a] for a in sorted_loads})==len(sorted_loads)
    sw_ratio=cm/(c0+cm+sum(CORNER_CAP['ss'][m] for m in master.values()))
    driver_name=mapping[driver.split(':')[0]]
    row=dict(net=name,driver=driver_name,fanout=len(loads),sinks='|'.join(load_dict[a] for a in sorted_loads),
       max_R_ohm=round(max(radius[a] for a in sorted_loads),5),ground_fF=round(c0,6),coupled_fF=round(cm,6),
       wire_fF=round(total,6),SS_charge_fraction=round(sw_ratio,7),cc_nodes=len(aggressors),**stats)
    return dict(row=row,tree=rs,load_names=load_dict,master=master,loads=sorted_loads,ground=cg,coupling=cc)
def extract(run,label,out):
    root=run/'runs/wokwi'
    if not root.exists():root=run
    spef,=root.glob('*-openroad-rcx/nom/'+TOP+'.nom.spef')
    nl,=root.glob('*-openroad-fillinsertion/'+TOP+'.nl.v')
    rcx,=root.glob('*-openroad-rcx/nom/rcx.log')
    text=nl.read_text()
    tie={net:driver for driver,net in re.findall(r'sg13cmos5l_tiehi (\S+)\s+\(\.L_HI\((\w+)\)\);',text)}
    ff=defaultdict(set);q_pins={};masters={}
    for typ,inst,pins in re.findall(r'(sg13cmos5l_dfrbpq_[12]) (\S+) \((.*?)\);',text,re.S):
        pin=find(r'\.RESET_B\(([^)]+)\)',pins).strip()
        if pin in tie:
            ff[pin].add(inst)
            masters[inst]=typ
            q_pins[inst]=find(r'\.Q\(([^)]+)\)',pins).strip()
    assert len(tie)==text.count(' sg13cmos5l_tiehi ') and len(ff)>400
    sections=spef.read_text().split('*D_NET ')
    header=sections[0]
    assert all(x in header for x in ('"PIN_CAP NONE"','*C_UNIT 1 PF','*R_UNIT 1 OHM','*T_UNIT 1 NS'))
    mapping=dict(re.findall(r'^(\*\d+) (\S+)$',header,re.M))
    groups=defaultdict(list)
    for part in sections[1:]:
        if ':L_HI O ' not in part or ':RESET_B I ' not in part:continue
        net=mapping[part.split(' ',1)[0]]
        data=extracted(net,part.split('*END')[0],mapping)
        assert data['row']['driver']==tie[net] and set(data['load_names'].values())==ff.pop(net)
        assert all(masters[inst]==data['master'][node] for node,inst in data['load_names'].items())
        groups[data['row']['fanout']].append(data)
    assert not ff,str(list(ff)[:3])
    assert len(masters) in (3054,3086)
    # Freeze the actual driven Q nets as well as the cell count. Each
    # reset capacitance is still selected from its own corner and master.
    large={i:q_pins[i] for i,t in masters.items() if t==MASTERS[1]}
    expected={} if len(masters)==3054 else {
        '_56632_':r'\soc.ports.gate[3]', '_56636_':r'\soc.ports.gate[7]'}
    assert large==expected, (large,expected)
    selected=[];rows=[]
    for count,cases in sorted(groups.items()):
        rows+= [c['row'] for c in cases]
        picks={}
        for k in ('ss_load_fF','ss_tau_ps','coupled_fF','SS_charge_fraction','max_R_ohm'):
            a=max(cases,key=lambda c:c['row'][k]);picks.setdefault(a['row']['net'],[a,[]])[1].append(k)
        for d,keys in picks.values():
            d.update(reasons=keys)
            selected.append(d)
    by_count={}
    for count,cases in sorted(groups.items()):
        stats={}
        for k in ('wire_fF','ground_fF','coupled_fF','SS_charge_fraction','max_R_ohm','ss_tau_ps','ff_tau_ps','ss_load_fF','ff_load_fF'):
            vals=sorted(c['row'][k] for c in cases)
            stats[k]=dict(median=median(vals),p99=vals[math.ceil(.99*len(vals))-1],maximum=vals[-1])
        by_count[count]=dict(nets=len(cases),sinks=len(cases)*count,stats=stats)
    sink_rows=[]; mixed=Counter(); unknown=0
    for item in rows:
        scopes=set()
        for sink in item['sinks'].split('|'):
            q=q_pins[sink]
            m=re.match(r'^soc\.(core\[\d+\]|engine\[\d+\]|mac_io|ports|bank_mail|pipe_io)\.',q.lstrip(chr(92)))
            if m:scopes.add(m[1])
            else:unknown+=1
            sink_rows.append(dict(net=item['net'],driver=item['driver'],fanout=item['fanout'],
                                  reset_inst=sink,Q_net=q,recognized_prefix=m[1] if m else ''))
        if len(scopes)>1:mixed[item['fanout']]+=1
    table(out/'reset_sinks.csv',sink_rows)
    rec=dict(label=label,groups=by_count,mixed_recognized_prefixes_by_fanout=mixed,unclassified_sinks=unknown,spef_sha256=digest(spef),netlist_sha256=digest(nl),
             rcx_threshold=[s for s in rcx.read_text().splitlines() if 'coupling capacitance less' in s],
             header=header.split('*NAME_MAP')[0],all_drivers=len(tie),direct_reset_nets=len(rows),master_counts=Counter(masters.values()),
             selected=[(d['row']['net'],d['row']['fanout'],d['reasons']) for d in selected])
    save(D/'scratch'/label/'all_rc.json',[d for k,cases in sorted(groups.items()) for d in cases])
    table(out/'reset_nets.csv',rows)
    save(out/'extraction.json',rec)
    save(out/'selected_rc.json',selected)
    for count,d in by_count.items():
        print(label,count,d['nets'],{k:d['stats'][k]['maximum'] for k in d['stats']},flush=True)
    return selected
if __name__=='__main__':
    assert __debug__
    label,run=sys.argv[1:3]
    assert re.fullmatch('[a-zA-Z0-9_-]+',label)
    path=D/'results'/label
    save(path/'technology.json',tech())
    extract(Path(run),label,path)
