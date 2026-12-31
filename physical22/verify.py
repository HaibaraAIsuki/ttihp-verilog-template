#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Exact moving-window density certificate for the PPE-1 8x4 floorplan.
Python 3.10+, no third-party packages. See README.md.
"""
from __future__ import annotations

import argparse
import collections
import csv
from decimal import Decimal
from fractions import Fraction as Q
import hashlib
import json
from pathlib import Path
import time

HERE = Path(__file__).resolve().parent
W, H = 1724160, 710640
SIDE = 100000
B = SIDE**2 // 2
DY = 3780
XMAX, YMAX = W-SIDE, H-SIDE


def nm(v):
    value = Decimal(v)*1000
    assert value == int(value)
    return int(value)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def geometry(path, changes=None):
    # Read the actual DEF independently of the main density tools.
    cells = {z["name"]: (nm(z["w"]), nm(z["h"]))
             for z in csv.DictReader((HERE/"cells.csv").open())}
    text = path.read_text()
    assert "UNITS DISTANCE MICRONS 1000 ;" in text
    assert "DIEAREA ( 0 0 ) ( 1724160 710640 ) ;" in text
    front, rest = text.split("\nCOMPONENTS ", 1)
    rows = collections.defaultdict(list)
    for line in front.splitlines():
        if not line.startswith("ROW "):
            continue
        r = line.split()
        assert r[2] == "CoreSite" and r[6] == "DO" and r[8:11] == ["BY","1","STEP"]
        assert r[11:13] == ["480","0"]
        x, y, n = int(r[3]), int(r[4]), int(r[7])
        rows[y].append((x, x+n*480))
    body = rest.split("END COMPONENTS",1)[0].splitlines()
    total = int(body[0].split()[0])
    placements = {}
    macros = 0
    islands=[]
    for line in body[1:]:
        if not line.strip():
            continue
        fields = line.split()
        assert fields[0] == "-" and fields[-7] in ("PLACED","FIXED"), fields
        assert fields[-6] == "(" and fields[-3] == ")" and fields[-2] in ("N","S","FN","FS")
        name, master = fields[1:3]
        if master.startswith("RM_"):
            assert fields[-7] == 'FIXED'
            sizes={'1024x32':(416640,336460),'512x32':(416640,191340),'256x16':(236800,118780)}
            w,h=sizes[master.split('_')[3]]
            x,y=int(fields[-5]),int(fields[-4])
            assert 0<=x<=W-w and 0<=y<=H-h
            assert all(x+w<=a or a+u<=x or y+h<=b or b+v<=y for a,b,u,v in islands)
            islands.append((x,y,w,h))
            macros += 1
            continue
        assert master.startswith("sg13cmos5l_")
        key = master[len("sg13cmos5l_"):]
        assert key in cells and name not in placements
        placements[name] = (int(fields[-5]), int(fields[-4]), key)
    assert macros == 6 and len(placements)+macros == total
    if changes is not None:
        changed = set()
        for entry in csv.DictReader(changes.open()):
            name = entry["name"].strip("{}")
            assert name not in changed
            changed.add(name)
            x, y, key = placements[name]
            assert (x,y) == (int(entry["x0_nm"]), int(entry["y0_nm"]))
            assert entry["cell"] == "sg13cmos5l_"+key
            placements[name] = (nm(entry["x1_um"]), nm(entry["y1_um"]), key)
    used = collections.defaultdict(list)
    fillers = collections.defaultdict(list)
    for x,y,key in placements.values():
        width,height = cells[key]
        assert height == DY
        bucket = fillers if key.startswith(("fill_","decap_")) else used
        bucket[y].append((x, x+width))
    assert used.keys() <= rows.keys() and fillers.keys() <= rows.keys()

    def merge(y, ranges):
        out = []
        for a,b in sorted(ranges):
            assert y%DY == 0 and 0 <= y <= H-DY and 0 <= a < b <= W
            assert a%480 == b%480 == 0
            if out:
                assert a >= out[-1][1], (y,a,b,out[-1])
                if a == out[-1][1]:
                    out[-1] = (out[-1][0],b)
                    continue
            out.append((a,b))
        return out

    # Exact row-level checks avoid accepting used area outside legal rows.
    for y in sorted(rows):
        rows[y] = merge(y, rows[y])
        used[y] = merge(y, used[y])
        for a,b in used[y]:
            assert any(r <= a and b <= s for r,s in rows[y]), (y,a,b)
        if fillers:
            assert merge(y, used[y]+fillers.get(y,[])) == rows[y]
    area = lambda group: sum(b-a for ranges in group.values() for a,b in ranges)*DY
    assert sum(w*h for x,y,w,h in islands)==332411008000
    assert 0<area(rows)<=1208172672000-332411008000
    for y,ranges in rows.items():
        for a,b in ranges:
            assert all(x+u<=a or b<=x or z+v<=y or y+DY<=z for x,z,u,v in islands)
    return rows, used, dict(legal_nm2=area(rows), active_nm2=area(used),
                            filled=bool(fillers), components=total,
                            changes=len(changed) if changes else 0)


def cuts(values,maximum):
    return sorted({0, maximum} | {v-d for v in values for d in (0,SIDE)
                                  if 0 <= v-d <= maximum})


def horizontal_events(group, xindex):
    # Exact area integration. For an interval [a,b], derivative of the moving
    # overlap jumps by +1,-1,-1,+1 at a-L, b-L, a, b respectively.
    result = {}
    for y,ranges in group.items():
        start = 0
        slope = 0
        jumps = collections.Counter()
        for a,b in ranges:
            start += max(0, min(b,SIDE)-a)
            for key,change in ((a-SIDE,1),(b-SIDE,-1),(a,-1),(b,1)):
                if key <= 0:
                    slope += change
                elif key < XMAX:
                    jumps[xindex[key]] += change
        result[y] = start, slope, [(i,j) for i,j in jumps.items() if j]
    return result


def line(y, events, steps):
    mass = 0
    velocity = 0
    delta = [0]*len(steps)
    for r,(static,speed,jumps) in events.items():
        h = min(y+SIDE,r+DY)-max(y,r)
        if h <= 0:
            continue
        mass += static*h
        velocity += speed*h
        for i,weight in jumps:
            delta[i] += h*weight
    values = [mass]
    for i,step in enumerate(steps):
        velocity += delta[i]
        mass += step*velocity
        values.append(mass)
    return values


class Peak:
    def __init__(self):
        self.num,self.den = -1,1

    def add(self,u,r,x,y,kind):
        assert 0 <= u <= r and r > 0
        if u*self.den > r*self.num:
            self.num,self.den = u,r
            self.x,self.y,self.kind = Q(x),Q(y),kind

    @property
    def value(self):
        return Q(self.num,self.den)


def direct(x,y,group):
    acc = 0
    for r,ranges in group.items():
        h = min(y+SIDE,r+DY)-max(y,r)
        if h > 0:
            for a,b in ranges:
                acc += h*max(0,min(x+SIDE,b)-max(x,a))
    return acc


def candidate_edge(p,q,regular,narrow):
    x0,y0,r0,u0 = p
    x1,y1,r1,u1 = q
    if (r0 < B) == (r1 < B):
        return
    if r0 > r1:
        p,q = q,p
        x0,y0,r0,u0 = p
        x1,y1,r1,u1 = q
    step = r1-r0
    num = u0*(r1-B)+u1*(B-r0)
    den = step*B
    for k,kind in ((regular,"boundary"),(narrow,"strict-side limit")):
        if num*k.den > den*k.num:
            lam = Q(B-r0,step)
            k.add(num,den,x0+lam*(x1-x0),y0+lam*(y1-y0),kind)


def sweep(rows,used):
    # Merge adjacent occupied intervals first. Only actual slopes matter.
    groups = (rows,used)
    xs = cuts((v for g in groups for ranges in g.values() for p in ranges for v in p),XMAX)
    ys = cuts((v for r in rows for v in (r,r+DY)),YMAX)
    index = {x:i for i,x in enumerate(xs)}
    steps = [b-a for a,b in zip(xs,xs[1:])]
    rs,us = [horizontal_events(g,index) for g in groups]
    regular,narrow = Peak(),Peak()
    mixed = []
    stats = collections.Counter(regular_vertices=0, narrow_vertices=0, zero_vertices=0,
                                threshold_vertices=0, regular_vertices_over_80=0,
                                narrow_vertices_over_85=0, empty_tiles=0)
    for j,y in enumerate(ys):
        r,u = line(y,rs,steps),line(y,us,steps)
        for i,x in enumerate(xs):
            a,b = r[i],u[i]
            assert 0 <= b <= a <= SIDE**2
            if a == 0:
                stats['zero_vertices'] += 1
            else:
                if a >= B:
                    k = regular
                    stats['regular_vertices'] += 1
                    if a == B: stats['threshold_vertices'] += 1
                    if 5*b>4*a:stats['regular_vertices_over_80'] += 1
                else:
                    k = narrow
                    stats['narrow_vertices'] += 1
                    if 20*b>17*a:stats['narrow_vertices_over_85'] += 1
                if b*k.den > a*k.num:
                    k.add(b,a,x,y,"vertex")
            if not i or not j:
                continue
            lo,hi = min(a,r[i-1],prev_r[i],prev_r[i-1]),max(a,r[i-1],prev_r[i],prev_r[i-1])
            if not hi: stats['empty_tiles'] += 1
            if lo < B <= hi:
                corners = ((xs[i-1],ys[j-1],prev_r[i-1],prev_u[i-1]),
                           (x,ys[j-1],prev_r[i],prev_u[i]),
                           (xs[i-1],y,r[i-1],u[i-1]),(x,y,a,b))
                mixed.append(corners)
        prev_r,prev_u = r,u
    for p,q,r,s in mixed:
        for a,b in ((p,q),(q,s),(s,r),(r,p)):
            candidate_edge(a,b,regular,narrow)
    stats.update(x_breaks=len(xs),y_breaks=len(ys),vertices=len(xs)*len(ys),
                 mixed_tiles=len(mixed))
    return regular,narrow,mixed,stats


def quadratic_ok(bottom,top):
    # bottom,top contain (r0,r1,u0,u1) in an order such that the boundary
    # lies where bottom_r(t)<=0<=top_r(t). Residuals have already been scaled.
    ra,rb,ua,ub = bottom
    rc,rd,uc,ud = top
    lo,hi = Q(0),Q(1)
    for a,b in ((ra,rb),(-rc,-rd)):
        # a*(1-t)+b*t <= 0
        if a>0 and b>0:
            return True
        if a>0:
            lo = max(lo,Q(a,a-b))
        if b>0:
            hi = min(hi,Q(a,a-b))
    if lo > hi:
        return True
    rn,rp = rb-ra,rd-rc
    un,up = ub-ua,ud-uc
    # On R=B the residual signs reduce to the sign of
    # G(t)=bottom_u(t)*top_r(t)-top_u(t)*bottom_r(t).
    c0 = ua*rc-uc*ra
    c1 = ua*rp+un*rc-uc*rn-up*ra
    c2 = un*rp-up*rn
    for x in (lo,hi):
        br,tr = ra+rn*x,rc+rp*x
        assert br <= 0 <= tr
        if br == tr:
            # This entire vertical line has R=B. Test both ends directly.
            if max(ua+un*x,uc+up*x)>0:
                return False
        elif c0+x*(c1+x*c2)>0:
            return False
    if c2<0:
        vertex=Q(-c1,2*c2)
        if lo<vertex<hi and c0+vertex*(c1+vertex*c2)>0:
            return False
    return True


def tile_ok(tile,cap):
    # cap is a rational occupancy ratio (e.g. 4/5). Test U <= cap*B at R=B.
    n,d = cap.numerator,cap.denominator
    r = [v[2]-B for v in tile]
    u = [v[3]*d-n*B for v in tile]
    low = r[0],r[1],u[0],u[1]
    high = r[2],r[3],u[2],u[3]
    return quadratic_ok(low,high) and quadratic_ok(high,low)


def prove(peak,tiles,stats,tag):
    cap = peak.value
    n,d = cap.numerator,cap.denominator
    test = []
    for tile in tiles:
        # If the residual is nonpositive at all corners then the whole
        # tile is certified by the nonnegative bilinear basis functions.
        if all(u*d<=n*r for _,_,r,u in tile):
            continue
        if all(u*d<=n*B for _,_,r,u in tile):
            continue
        test.append(tile)
    stats[tag+"_quadratic_tiles"] = len(test)
    def certified(limit):
        return all(tile_ok(t,limit) for t in test)
    if certified(cap):
        return cap
    # A curved-boundary stationary point may beat the edge witness. Return
    # a rigorous bracket, including the case where the narrow side is open.
    lo,hi = cap,Q(1)
    assert certified(hi)
    for _ in range(48):
        mid = (lo+hi)/2
        if certified(mid):
            hi = mid
        else:
            lo = mid
    return hi


def result(peak,upper,limit,rows,used):
    x,y = peak.x, peak.y
    r,u = direct(x,y,rows),direct(x,y,used)
    assert 0<r and Q(u,r) == peak.value
    assert (r==B if peak.kind!="vertex" else True)
    if limit==80:
        assert r>=B
    else:
        assert r<B or peak.kind=="strict-side limit"
    verdict = "PASS" if 100*upper<=limit else "FAIL" if 100*peak.value>limit else "INCONCLUSIVE"
    return dict(limit_pct=limit, verdict=verdict, exact=upper==peak.value,
                lower_pct=float(100*peak.value),upper_pct=float(100*upper),
                lower_ratio=str(peak.value),upper_ratio=str(upper),
                witness_kind=peak.kind,x_nm=str(x),y_nm=str(y),legal_nm2=str(r),used_nm2=str(u))


def run(name,args):
    source = Path(name)
    changes = None
    if not source.is_file():
        assert source.name == name
        changes = args.plans/name/"changes.csv"
        source = args.base
        if not source:
            raise FileNotFoundError(f"Missing DEF {name}. For plan verification, supply --base.")
    started = time.monotonic()
    rows,used,info = geometry(source,changes)
    regular,narrow,mixed,stats = sweep(rows,used)
    out = dict(def_sha256=digest(source),cells_sha256=digest(HERE/"cells.csv"),
               plan_sha256=digest(changes) if changes else None,geometry=info)
    out["mean_pct"] = 100*info["active_nm2"]/info["legal_nm2"]
    out["active_die_pct"] = 100*info["active_nm2"]/(W*H)
    out["active_and_srams_die_pct"] = 100*(info["active_nm2"]+332411008000)/(W*H)
    for tag,k,lim in (("regular",regular,80),("narrow",narrow,85)):
        high = prove(k,mixed,stats,tag)
        out[tag] = result(k,high,lim,rows,used)
    out["scan"] = dict(stats)
    print(name, "%.2fs"%(time.monotonic()-started),json.dumps(out,indent=2),flush=True)
    if args.out:
        args.out.mkdir(parents=True,exist_ok=True)
        key = name if changes else source.stem+"-"+out["def_sha256"][:12]
        (args.out/(key+".json")).write_text(json.dumps(out,indent=2)+"\n")


def selftest():
    # Test a genuinely curved branch. R=B-1+4xy, U=B/2-x-y.
    # At R=B, xy=1/4 and the maximum U=B/2-1 occurs at x=y=1/2.
    tile=[(x,y,B-1+4*x*y,B//2-x-y) for y in (0,1) for x in (0,1)]
    assert tile_ok(tile,Q(B//2-1,B))
    assert not tile_ok(tile,Q(10*(B//2)-11,10*B))
    # A vertical segment R=B makes the interpolation formula 0/0.
    tile=[(x,y,B-1+2*x,B//2+y) for y in (0,1) for x in (0,1)]
    assert tile_ok(tile,Q(B//2+1,B))
    assert not tile_ok(tile,Q(B//2,B))
    # A corner with zero legal area must never be used as a ratio.
    reg,nar = Peak(),Peak()
    candidate_edge((0,0,0,0),(100,0,2*B,B),reg,nar)
    assert reg.kind=="boundary" and nar.kind=="strict-side limit"
    assert reg.x==nar.x==50 and reg.value==nar.value==Q(1,2)
    # Equality belongs to the regular side even when the narrow side
    # approaches the same value.
    candidate_edge((0,0,0,0),(100,0,B,B),reg,nar)
    assert reg.value==nar.value==1 and reg.x==nar.x==100


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Assertions must be enabled.")
    selftest()
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("inputs",nargs="+",help="Final DEF file or placement plan tag")
    ap.add_argument("--base",type=Path,help="Unfilled DEF before applying plan changes")
    ap.add_argument("--plans",type=Path,default=HERE.parent/"plans")
    ap.add_argument("--out",type=Path,help="Optional directory for machine-readable reports")
    args=ap.parse_args()
    for name in args.inputs:
        run(name,args)
