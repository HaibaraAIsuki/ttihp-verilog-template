# SPDX-License-Identifier: Apache-2.0
"""Aggregate bounded startup and interference experiments, retaining negative controls."""
from tie_audit import *

def read(p):
    with p.open(newline='') as f:
        return list(csv.DictReader(f))
def stratify(data):
    groups=defaultdict(list)
    for row in data:groups[int(row['simulated_loads'])].append(row)
    return sorted(groups.items())
def lo(rows,key):return min(float(r[key]) for r in rows)
def hi(rows,key):return max(float(r[key]) for r in rows)
def guard_summary(rows):
    groups=defaultdict(list)
    for r in rows:
        key=(int(r['simulated_loads']),r['net'],r['pvt'],float(r['ramp_ns']))
        groups[key].append(r)
    result=[]
    for (k,n,c,ramp),data in sorted(groups.items()):
        observations={float(r['delay_from_full_rail_to_clk_start_ns']):float(r['q_at_end_ratio']) for r in data}
        assert len(observations)==13
        failed=[t for t,q in observations.items() if q<.8]
        later=[t for t,q in observations.items() if t>max(failed,default=-1)]
        result.append(dict(net=n,loads=k,pvt=c,ramp_ns=ramp,trials=len(data),failures=len(failed),
               last_failed_ns=max(failed,default=''),first_followed_by_only_passes_ns=min(later,default=''),
               first_edge_3ns_min_Q_VDD=observations[3.0]))
    return result
def disturbance(rows):
    worst=min(rows,key=lambda r:float(r['min_rst_ratio']))
    return dict(trials=len(rows),min_pre_Q_VDD=lo(rows,'pre_q_ratio'),
                min_reset_VDD=float(worst['min_rst_ratio']),worst_net=worst['net'],worst_reset_pin=worst['worst_pin'],
                worst_pvt=worst['pvt'],max_to90_ps=hi(rows,'recovery90_ps'),
                min_Q_VDD=lo(rows,'min_q_ratio'),below_80pct_Q=sum(float(r['min_q_ratio'])<.8 for r in rows),
                low_Q_count=sum(int(r['low_q_count']) for r in rows),
                minimum_final_Q_VDD=lo(rows,'q_at_end_ratio'))
def summarize(label,wait_full=True):
    assert re.fullmatch(r'[a-zA-Z0-9_-]+',label)
    folder=D/'results'/label
    ex=json.loads((folder/'extraction.json').read_text())
    sel=json.loads((folder/'selected_rc.json').read_text())
    primary=read(folder/'primary.csv');stress=read(folder/'stress.csv')
    matched=read(folder/'matched.csv') if '3' in ex['groups'] else []
    guards=read(folder/'guard.csv')
    clocked=read(folder/'clocked.csv')
    assert len(clocked)==18*len(ex['groups'])
    full=read(folder/'full.csv') if wait_full else []
    resets=read(folder/'reset_nets.csv')
    raw={r['net']:r for r in resets}
    assert len(raw)==len(resets)==ex['direct_reset_nets']
    if wait_full:
        assert len(full)==len(resets) and {r['net'] for r in full}==set(raw)
        assert all(int(r['simulated_loads'])==int(raw[r['net']]['fanout']) and r['pvt']=='ss'
                   and float(r['aggressor_edge_ps'])==20 and r['scenario']=='coupling' for r in full)
    assert len(primary)==3*len(sel)+30*len(ex['groups'])
    assert len(guards)==117*len(ex['groups']) and len(stress)==20*len(ex['groups'])
    assert len(matched)==(54 if '3' in ex['groups'] else 0)
    gs=guard_summary(guards)
    table(folder/'clock_boundary.csv',gs)
    summary=dict(label=label,full_nominal_wires_SS=wait_full,groups={},
                 runs=dict(primary=len(primary),stress=len(stress),matched=len(matched),guard=len(guards),clocked=len(clocked),full=len(full)))
    for k,rows in stratify(primary):
        d=summary['groups'][k]={}
        startup=[x for x in rows if x['scenario']=='startup']
        g=[x for x in gs if x['loads']==k]
        d['startup']=dict(trials=len(startup),load_net=startup[0]['net'],
           max_20_80_ps=hi(startup,'t20_80_ps'),max_90_after_rail_ps=hi(startup,'t90_after_rail_full_ps'),
           min_clock_minus_t90_ns=lo(startup,'clock_minus_t90_ns'),min_q3_VDD=lo(startup,'q_at_end_ratio'),
           min_reset_at_or_after_850ps_before_clock_VDD=lo(startup,'start_min_rst_before_clk'),
           guard_trials=sum(x['trials'] for x in g),guard_misses=sum(x['failures'] for x in g),
           last_observed_miss_ns=max((x['last_failed_ns'] for x in g if x['last_failed_ns']!=''),default=None),
           first_subsequent_passing_grid_ns=max((x['first_followed_by_only_passes_ns'] for x in g),default=None)
                    if all(x['first_followed_by_only_passes_ns']!='' for x in g) else None)
        for scenario in ('quiet','coupling','clamp'):
            rr=[x for x in rows if x['scenario']==scenario]
            d[scenario]=disturbance(rr)
        for scale in (1,2,4):
            z=[r for r in stress if int(r['CC_multiplier'])==scale and int(r['simulated_loads'])==k]
            d['stress_'+str(scale)]=disturbance(z)
        col=[r for r in clocked if int(r['simulated_loads'])==k]
        d['clocked']=dict(trials=len(col),quiet_controls=sum(x['scenario']=='capture_quiet' for x in col),
              max_pre_Q_VDD=hi(col,'max_pre_Q_VDD'),min_Q_VDD=lo(col,'minimum_Q_1p5ns_after_clock_VDD'),
              misses=sum(float(x['minimum_Q_1p5ns_after_clock_VDD'])<.8 or float(x['max_pre_Q_VDD'])>.2 for x in col))
        if wait_full:
            f=[r for r in full if int(r['simulated_loads'])==k]
            d['all_nets']=disturbance(f)
            d['all_nets']['sinks']=len(f)*k
        # At 20 ps, compare nominal PVT cases with a smaller transient integration limit.
        fine=[r for r in stress if int(r['simulated_loads'])==k and r['pvt'] in CORNERS and
              float(r['step_limit_ps'])==1 and int(r['CC_multiplier'])==1]
        err=[]
        for r in fine:
            p,=[p for p in rows if p['net']==r['net'] and p['pvt']==r['pvt'] and p['phase']=='high' and
                p['scenario']=='coupling' and float(p['aggressor_edge_ps'])==20]
            err.append(abs(float(p['min_rst_ratio'])-float(r['min_rst_ratio'])))
        assert len(err)==3
        d['peak_delta_5ps_vs_1ps_step_VDD']=round(max(err),7)
        if matched:
            z=[r for r in matched if int(r['simulated_loads'])==k]
            u=[r for r in z if r['scenario']=='startup']
            d['fixed_interconnect']=dict(net=z[0]['net'],max_startup_t90_ps=hi(u,'t90_after_rail_full_ps'),
              min_updated_Q_VDD=lo(u,'q_at_end_ratio'),
              coupling=disturbance([r for r in z if r['scenario']=='coupling']),
              clamp=disturbance([r for r in z if r['scenario']=='clamp']))
        print(label,k,'loads','t90',d['startup']['max_90_after_rail_ps'],'miss through',
           d['startup']['last_observed_miss_ns'],'pass grid',d['startup']['first_subsequent_passing_grid_ns'],
           'worst_RST',d.get('all_nets',d['coupling'])['min_reset_VDD'],
           'clamp responses',d['clamp']['low_Q_count'],'integration refinement',d['peak_delta_5ps_vs_1ps_step_VDD'])
    save(folder/('summary.json' if wait_full else 'sample.json'),summary)
    return summary
if __name__=='__main__':
    assert __debug__
    for label in sys.argv[1:]:
        if label!='--sample':summarize(label,'--sample' not in sys.argv)
