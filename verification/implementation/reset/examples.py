# SPDX-License-Identifier: Apache-2.0
"""Audit example decks and export small numerical waveforms from repeat runs."""
from tie_audit import *
from report import read
import subprocess
def examples(tag):
    assert re.fullmatch(r'[a-zA-Z0-9_-]+',tag)
    dst=D/'results'/tag
    out=dst/'examples'
    out.mkdir(exist_ok=True)
    rc={e['row']['net']:e for e in json.loads((D/'scratch'/tag/'all_rc.json').read_text())}
    primary=read(dst/'primary.csv')
    k=max(int(r['simulated_loads']) for r in primary)
    def largest(rows):
        return [r for r in rows if int(r['simulated_loads'])==k and r['pvt']=='ss']
    guard=largest(read(dst/'guard.csv'))
    late=[r for r in guard if float(r['q_at_end_ratio'])<.8]
    cases=[
        ('rail_plus_3ns','primary',max((r for r in largest(primary) if r['scenario']=='startup'),key=lambda r:float(r['t90_after_rail_full_ps']))),
        ('min_reset','full',min(read(dst/'full.csv'),key=lambda r:float(r['min_rst_ratio']))),
        ('hard_fault','primary',next(r for r in largest(primary) if r['scenario']=='clamp')),
        ('data_capture','clocked',next(r for r in largest(read(dst/'clocked.csv')) if r['scenario']=='capture' and int(r['offset_ps'])==0))]
    if late:
        cases.append(('early_clock_miss','guard',max(late,key=lambda x:float(x['delay_from_full_rail_to_clk_start_ns']))))
    idx=[]
    for label,mode,row in cases:
        root=D/'scratch'/tag/mode/row['index']
        deck=root/'case.cir'
        assert digest(deck)==row['deck_sha256']
        path=D/'scratch'/tag/'examples'/label
        path.mkdir(exist_ok=True,parents=True)
        (path/'spinit').touch()
        env=dict(os.environ,HOME=str(path),SPICE_SCRIPTS=str(path),TMPDIR=str(path),OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1')
        with (path/'log').open('w') as log:
            subprocess.run([NG,'-n','-b',deck],cwd=path,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=120,check=True)
        assert not re.search(r'(?i)error:|warning:|timestep too small|aborted|failed',(path/'log').read_text())
        wave=path/'wave.dat'
        vals=[list(map(float,line.split())) for line in wave.read_text().splitlines()[1:] if line.strip()]
        assert len(vals)==int(row['samples'])
        n=int(row['simulated_loads']);v=float(row['vdd_V'])
        if mode=='full':
            assert abs(float(row['min_rst_ratio'])-min(min(r[4:4+n]) for r in vals if r[0]>=3.999999e-9)/v)<1e-6
        if mode=='guard':
            assert min(vals[-1][4+n:])/v < .8
        if row['scenario']=='clamp':
            assert all(min(r[i] for r in vals if r[0]>=4e-9)<.5*v for i in range(4+n,4+n*2))
        if mode=='clocked':assert min(vals[-1][4+n:])/v>.8
        # Select regular samples and retain extrema of every input and output.
        keep=set(range(0,len(vals),max(1,len(vals)//350))) | {len(vals)-1}
        for col in range(1,4+n*2):
            for op in (min,max):
                keep.add(op(range(len(vals)),key=lambda i:vals[i][col]))
                if mode!='guard' and row['scenario']!='startup':
                    keep.add(op((i for i,x in enumerate(vals) if x[0]>3e-9),key=lambda i:vals[i][col]))
        item=rc[row['net']]
        sinks=[item['load_names'][a] for a in item['loads'][:n]]
        columns=['time_ns','VDD_V','tie_V','CLK_V']+[f'RESET_B_{s}_V' for s in sinks]+[f'Q_{s}_V' for s in sinks]
        table(out/(label+'.csv'),[dict(zip(columns,[round(vals[i][0]*1e9,8),*vals[i][1:]])) for i in sorted(keep)])
        template=deck.read_text().replace(str(PDK),'@PDK@').replace(str(D/'scratch/osdi'),'@OSDI@')
        (out/(label+'.cir.in')).write_text(template)
        idx.append(dict(example=label,mode=mode,index=row['index'],net=row['net'],original_sha256=row['deck_sha256'],
                        ngspice_samples=len(vals),samples_exported=len(keep)))
    table(out/'index.csv',idx)
if __name__=='__main__':
    for name in sys.argv[1:]:examples(name)
