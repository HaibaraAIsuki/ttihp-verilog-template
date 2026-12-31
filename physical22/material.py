#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Reconcile GDS placement and user pin geometry and sample routed metal coverage.
Read-only KLayout check for the 8 x 4 IHP layout. Dimensions in integral nm.
Metal coverage includes hierarchical SRAM and cell geometry, rails, all vias'
metal enclosures and ordinary wiring on drawing datatype 0. A comparison
screen over sampled windows only. Run the official DRC decks separately.
"""
import argparse,csv,hashlib,json,re
from collections import Counter
from pathlib import Path
import klayout.db as db
HERE=Path(__file__).resolve().parent
W,H=1724160,710640
TOP='tt_um_haibara_ppe1_cplus'
LAYER={1:8,2:10,3:30,4:50}
def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
def check(final,folder,placement_only=False):
    gds,=(final/'gds').glob('*.gds')
    definition,=(final/'def').glob('*.def')
    layout=db.Layout();layout.read(str(gds));top=layout.top_cell()
    assert layout.dbu==0.001 and top.name==TOP and top.bbox()==db.Box(0,0,W,H)
    raw=definition.read_text()
    assert 'UNITS DISTANCE MICRONS 1000 ;' in raw and 'DIEAREA ( 0 0 ) ( 1724160 710640 ) ;' in raw
    # Compare cell origins and orientation. Some cell drawing shapes extend
    # beyond the legal site rectangle, so do not substitute their GDS bboxes.
    dims={'sg13cmos5l_'+row['name']:(round(1000*float(row['w'])),round(1000*float(row['h']))) for row in csv.DictReader((HERE/'cells.csv').open())}
    for part,wh in [('1024x32',(416640,336460)),('512x32',(416640,191340)),('256x16',(236800,118780))]:
        dims['RM_IHPSG13_1P_'+part+'_c2_bm_bist']=wh
    comp=raw.split('\nCOMPONENTS ',1)[1].split('END COMPONENTS',1)[0]
    supplied=Counter();actual=Counter();macros=0;active=0
    for c,x,y,o in re.findall(r'(?m)^    - \S+ (\S+).*?\+ (?:FIXED|PLACED) \( (\d+) (\d+) \) (N|FS|FN|S) ;',comp):
        w,h=dims[c];u=int(x)+(w if o in ('FN','S') else 0);v=int(y)+(h if o in ('FS','S') else 0)
        supplied[(c,u,v,2 if o in ('FN','S') else 0,o in ('FN','FS'))]+=1
        if c.startswith('RM_IHP'):macros+=1
        elif not c.startswith(('sg13cmos5l_decap_','sg13cmos5l_fill_')):active+=w*h
    assert sum(supplied.values())==int(comp.split()[0]) and macros==6
    for i in top.each_inst():
        c=i.cell.name
        if c.startswith('VIA_'):continue
        assert c in dims and i.size()==1 and not i.is_complex(),(c,i)
        tr=i.trans
        actual[c,tr.disp.x,tr.disp.y,tr.angle,tr.is_mirror()]+=1
    assert supplied==actual,((supplied-actual).most_common(5),(actual-supplied).most_common(5))
    defpins=raw.split('\nPINS ',1)[1].split('END PINS',1)[0]
    signals={}
    for ent in defpins.split('\n    - ')[1:]:
        name=ent.split()[0]
        if name in ('VPWR','VGND'):continue
        x,y=map(int,re.search(r'PLACED \( (\d+) (\d+) \) N ;',ent).groups())
        assert '+ LAYER Metal4 ( -150 -500 ) ( 150 500 )' in ent and y==710140
        signals[name]=x,y
    assert len(signals)==43
    labels=[(s.text.string,s.text.x,s.text.y) for s in top.shapes(layout.find_layer(50,25)).each()]
    assert len(labels)==45 and len(set(t[0] for t in labels))==45
    assert {a:(b,c) for a,b,c in labels if a not in ('VPWR','VGND')}==signals
    rects=Counter(str(s.bbox()) for s in top.shapes(layout.find_layer(50,2)).each() if s.is_box())
    for x,y in signals.values():
        assert rects[str(db.Box(x-150,y-500,x+150,y+500))]==1
    cfg=dict(gds_digest=sha(gds),def_digest=sha(definition),klayout=db.__version__,comparison=True,
             components=sum(actual.values()),standard_cells=sum(actual.values())-6,macros=macros,active_um2=active/1e6,signal_pins=len(signals),user_pins=24,metals={})
    folder.mkdir(exist_ok=False,parents=True)
    (folder/'placement.json').write_text(json.dumps(cfg,indent=2)+'\n')
    print('reconciled',cfg['components'],'cell + macro origins, masters, orientations and',len(signals),'signal labels and rectangles',flush=True)
    if placement_only:return
    def grid(total):
        return sorted(set(range(0,total,25000))|{total,total-100000})
    X=grid(W);Y=grid(H)
    xwin=[(i,X.index(x+100000)) for i,x in enumerate(X) if x+100000 in X]
    ywin=[(j,Y.index(y+100000)) for j,y in enumerate(Y) if y+100000 in Y]
    windows={(X[i],Y[j]):{} for i,u in xwin for j,v in ywin}
    for h,p in LAYER.items():
        layer=layout.find_layer(p,0)
        assert layer is not None
        totals=[[0]*len(X) for _ in Y]
        area=0
        for j,(b,t) in enumerate(zip(Y,Y[1:])):
            row=0
            for i,(l,r) in enumerate(zip(X,X[1:])):
                box=db.Box(l,b,r,t)
                region=db.Region(top.begin_shapes_rec_overlapping(layer,box))
                mass=int((region & db.Region(box)).merged().area())
                assert 0<=mass<=(t-b)*(r-l)
                area+=mass;row+=mass
                totals[j+1][i+1]=row+totals[j][i+1]
        assert area==totals[-1][-1]
        k='Metal'+str(h);peak=(-1,None,None)
        for i,u in xwin:
            for j,v in ywin:
                value=totals[v][u]-totals[v][i]-totals[j][u]+totals[j][i]
                pct=value/1e8
                windows[X[i],Y[j]][k]=pct
                peak=max(peak,(pct,X[i],Y[j]))
        cfg['metals'][k]=dict(layer=f'{p}/0',area_um2=area/1e6,mean_pct=100*area/W/H,peak_pct=peak[0],peak_xy_um=[peak[1]/1e3,peak[2]/1e3])
        print(k,cfg['metals'][k],flush=True)
    with (folder/'windows.csv').open('w') as fd:
        cols=['Metal'+str(k) for k in LAYER]
        out=csv.writer(fd);out.writerow(['x_um','y_um']+cols)
        for (x,y),z in sorted(windows.items()):out.writerow([x/1000,y/1000]+[z[k] for k in cols])
    cfg.update(window_um=100,step_um=25,anchors=len(windows),extra_edge_windows=True)
    (folder/'geometry.json').write_text(json.dumps(cfg,indent=2)+'\n')
if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions.')
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('final',type=Path)
    a.add_argument('dest',type=Path)
    a.add_argument('--placement-only',action='store_true')
    args=a.parse_args()
    check(args.final,args.dest,args.placement_only)
