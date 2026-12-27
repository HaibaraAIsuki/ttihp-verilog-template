# SPDX-License-Identifier: Apache-2.0
from decimal import Decimal
from librelane.steps import Step, StepError
from librelane.state import DesignFormat

def check_electrical(metrics):
    corners = ['nom_fast_1p32V_m40C', 'nom_slow_1p08V_125C', 'nom_typ_1p20V_25C']
    for k in ['route__drc_errors', 'antenna__violating__nets', 'antenna__violating__pins',
              'design__critical_disconnected_pin__count', 'design__disconnected_pin__count']:
        if metrics.get(k) != 0:
            raise StepError(f"Routing metric {k} unavailable or nonzero")
    for suffix in [''] + ['__corner:' + c for c in corners]:
        for kind in ['fanout', 'slew', 'cap']:
            k = 'design__max_' + kind + '_violation__count' + suffix
            if metrics.get(k) != 0:
                raise StepError(f"Electrical metric {k} unavailable or nonzero")
        for kind in ['setup', 'hold']:
            k = 'timing__' + kind + '__ws' + suffix
            value = Decimal(str(metrics.get(k, 'NaN')))
            if not value.is_finite() or value < 0:
                raise StepError(f"Slack {k} unavailable or negative")

@Step.factory.register()
class Electrical(Step):
    id = "Project.Electrical"
    name = "Require extracted timing, fanout, slew and capacitance at all three corners"
    inputs = [DesignFormat.SPEF]
    outputs = []

    def run(self, state_in, **kwargs):
        check_electrical(state_in.metrics)
        return {}, {}

from pathlib import Path
from librelane.steps.openroad import OpenROADStep, DetailedRouting, RepairAntennasPostDRT

PHYSICAL = Path(__file__).resolve().parent / "physical22"

@Step.factory.register()
class Isolate(OpenROADStep):
    id = "Project.Isolate"
    name = "Isolate SRAM terminals and split long buffered branches"
    outputs = [DesignFormat.ODB, DesignFormat.DEF, DesignFormat.NETLIST, DesignFormat.POWERED_NETLIST]

    def get_script_path(self):
        return str(Path(__file__).with_name("isolate.tcl"))

    def run(self, state_in, **kwargs):
        pdk = Path(self.config['PDK_ROOT']) / self.config['PDK']
        entries, splits, extras, moves, rewire = terminal_sites(Path(state_in[DesignFormat.DEF]), pdk / 'libs.ref')
        if len(entries) != 459:
            raise StepError(f"Unexpected SRAM terminal count {len(entries)}")
        output = Path(self.step_dir) / 'terminals.tcl'
        output.write_text('set plan {\n' + ''.join(entries) + '}\n')
        with output.open('a') as stream:
            stream.write('set splits {\n' + ''.join(splits) + '}\n')
            stream.write('set moves {\n' + ''.join(moves) + '}\n')
            stream.write('set rewire {\n' + ''.join(rewire) + '}\n')
            stream.write('set extras {\n' + ''.join(extras) + '}\n')
        return super().run(state_in, **kwargs)


def terminal_sites(placement, library):
    """Assign disjoint legal sites on the actual post-GRT DEF, in integer DBU."""
    import re
    from collections import defaultdict

    def dbu(value):
        scaled = Decimal(value) * 1000
        if scaled != int(scaled):
            raise StepError(f'Off-grid LEF dimension {value}')
        return int(scaled)

    text = placement.read_text()
    if 'UNITS DISTANCE MICRONS 1000 ;' not in text:
        raise StepError('Unexpected DEF unit')
    lef = (library / 'sg13cmos5l_stdcell/lef/sg13cmos5l_stdcell.lef').read_text()
    widths = {k: dbu(w) for k,w in re.findall(
        r'^MACRO (\S+).*?^  SIZE ([\d.]+) BY 3\.78 ;', lef, re.M | re.S)}
    free, orientations = defaultdict(set), {}
    rows = r'^ROW \S+ CoreSite (\d+) (\d+) (N|FS) DO (\d+) BY 1 STEP 480 0 ;'
    for a,b,o,n in re.findall(rows, text, re.M):
        x,y = int(a),int(b)
        free[y].update(range(x,x+480*int(n),480))
        orientations[y] = {'N':'R0','FS':'MX'}[o]

    cells = re.findall(r'^\s*- (\S+) (sg13cmos5l_\S+) .*?\+ (?:PLACED|FIXED) \( (\d+) (\d+) \) \S+ ;', text, re.M)
    macros = re.findall(r'- (\S+) (RM_IHP\S+) \+ FIXED \( (\d+) (\d+) \) (\S+) ;',text)
    total = int(re.search(r'^COMPONENTS (\d+) ;', text, re.M)[1])
    if len(macros)!=6 or len(cells)+len(macros)!=total:
        raise StepError('Unrecognized DEF components')
    for _,cell,x,y in cells:
        free[int(y)].difference_update(range(int(x),int(x)+widths[cell],480))

    ends = []
    for inst,cell,x,y,orient in macros:
        if orient not in ('N','FS'):
            raise StepError(f'Unexpected SRAM orientation {orient}')
        lef = (library / 'sg13cmos5l_sram/lef' / (cell+'.lef')).read_text()
        height = dbu(re.search(r'SIZE [\d.]+ BY ([\d.]+)',lef)[1])
        yref = int(y)+(height if orient=='FS' else 0)
        for pin in re.findall(r'^  PIN (A_(?:(?:DIN|DOUT|BM|ADDR)\[\d+\]|REN|WEN|MEN))$',lef,re.M):
            if '( '+inst+' '+pin+' )' not in text:
                continue
            port = lef.split('  PIN '+pin+'\n')[1].split('  END '+pin+'\n')[0]
            a,b = re.search(r'LAYER Metal2\s*;\s*RECT ([\d.]+) 0 ([\d.]+) ',port).groups()
            px = int(x)+(dbu(a)+dbu(b))//2
            output = pin.startswith('A_DOUT')
            if ('DIRECTION OUTPUT' in port)!=output:
                raise StepError(f'Unexpected SRAM terminal {inst}/{pin}')
            # Allocate wider drivers first. Add a second stage on each enable.
            priority = 0 if output else 1 if pin.startswith(('A_DIN','A_BM')) else 2
            ends.append((priority,inst,pin,px,yref))
            if pin=='A_MEN':
                ends.append((3,inst,pin,px,yref))

    def nearest(px,py,width,radius=120000):
        best = None
        for y,row in free.items():
            dy=abs(y+1890-py)
            if dy>radius or (best and dy>best[0]):
                continue
            for x in range((px-radius)//480*480,px+radius,480):
                cost = dy+abs(x+width//2-px)
                if (not best or cost<=best[0]) and all(q in row for q in range(x,x+width,480)):
                    best = min(best or (cost,x,y),(cost,x,y))
        if best is None:
            if radius==120000:
                print('WIDER site',px,py,width,flush=True)
                return nearest(px,py,width,240000)
            raise StepError('No vacant site near SRAM')
        return best[1:]

    plan = []
    for priority,inst,pin,xref,yref in sorted(ends,key=lambda v:v[0]):
        direction,kind = ('INPUT','sg13cmos5l_buf_2') if priority else ('OUTPUT','sg13cmos5l_buf_4')
        w=widths[kind]
        x,y=nearest(xref,yref,w)
        free[y].difference_update(range(x,x+w,480))
        plan.append(f'    {{{inst}}} {{{pin}}} {direction} {kind} {x/1000:.3f} {y/1000:.3f} {orientations[y]}\n')
    # Diodes added in detailed routing are loads too. Split long buffered
    # signal nets with two separated sink clusters before antenna repair.
    # Leave at most five functional loads per side and reserve a legal
    # midpoint site from the same grid as the SRAM isolation buffers.
    xy = {inst:(int(x),int(y)) for inst,_,x,y in cells}
    drivers = {inst for inst,kind,_,_ in cells if kind.startswith('sg13cmos5l_buf_')}
    flops = {inst for inst,kind,_,_ in cells if kind.startswith('sg13cmos5l_df')}
    kinds = {inst:kind for inst,kind,_,_ in cells}
    targets, upstream = {}, {}
    splits = []
    section = text.split('\nNETS ',1)[1].split('\nEND NETS',1)[0]
    for entry in section.split('\n    - ')[1:]:
        name,_,body = entry.partition(' ')
        if ' + USE SIGNAL' not in body:
            continue
        pins = re.findall(r'\( (\S+) (\S+) \)', body.partition(' + USE SIGNAL')[0])
        # Trace point-to-point data chains backward from the half-cycle
        # map registers and physical outputs. Ignore fanout and shared nets.
        if name.startswith(('uio_out[','uio_oe[')):
            targets[name] = ('PIN',name)
        if name.startswith(('soc.ports.mapped','soc.ports.gate')):
            for inst,pin in pins:
                if pin=='Q' and inst in flops:
                    targets[name] = (inst,'D')
        if len(pins)==2:
            for index,(inst,pin) in enumerate(pins):
                if inst in xy and pin in ('X','Y'):
                    upstream[pins[1-index]] = inst
        if not 6 <= len(pins) <= 9 or any(inst not in xy for inst,_ in pins):
            continue
        # A long register branch with four remote gates can attract four
        # diode loads after routing. Separate the remote cluster before
        # antenna repair. Keep clocks, resets and all drivers on their nets.
        source = [inst for inst,pin in pins if pin=='Q' and inst in flops]
        from_flop = bool(source)
        if not from_flop and len(pins)>=7:
            source = [inst for inst,pin in pins if pin=='X' and inst in drivers]
        if len(source)!=1:
            continue
        sx,sy = xy[source[0]]
        rows_y = sorted({xy[inst][1] for inst,_ in pins})
        if len(rows_y)<2:
            continue
        gap,lo,hi = max((b-a,a,b) for a,b in zip(rows_y,rows_y[1:]))
        sinks = [(inst,pin) for inst,pin in pins if (xy[inst][1]<hi)!=(sy<hi)]
        width = widths['sg13cmos5l_buf_4']
        xs = [xy[inst][0] for inst,_ in pins]
        span = max(xs)-min(xs)+rows_y[-1]-rows_y[0]
        if from_flop and (gap<200000 or not 3<=len(sinks)<=4 or len(pins)-len(sinks)>5):
            continue
        if from_flop or (gap>=250000 and 2<=len(sinks)<=5 and len(pins)-len(sinks)<=5):
            mx = sum(xy[inst][0] for inst,_ in sinks)//len(sinks)
            x,y = nearest((sx+mx)//2,(lo+hi)//2,width)
        elif len(pins)==9 and span >= 250000:
            # A fully loaded buffer has no capacity left for a single diode.
            # Split off the four receivers furthest from the driver.
            def distance(pin):
                px,py = xy[pin[0]]
                return abs(px-sx)+abs(py-sy)
            sinks = sorted((p for p in pins if p[0]!=source[0]),key=distance)[-4:]
            mx = sum(xy[inst][0] for inst,_ in sinks)//4
            my = sum(xy[inst][1] for inst,_ in sinks)//4
            x,y = nearest((sx+mx)//2,(sy+my)//2,width)
        else:
            continue
        free[y].difference_update(range(x,x+width,480))
        group = ' '.join(f'{{{inst}}} {{{pin}}}' for inst,pin in sinks)
        splits.append(f'    {{{name}}} {x/1000:.3f} {y/1000:.3f} {orientations[y]} {{{group}}}\n')
    # Shorten long first hops from complex gates. Keep the last pad
    # driver fixed. Reuse only existing wire and placement buffers.
    moves = []
    for _,sink in sorted(targets.items()):
        chain = []
        driver = upstream.get(sink)
        while driver and driver.startswith(('place','wire')) and driver in drivers:
            chain.append(driver)
            driver = upstream.get((driver,'A'))
        if not chain or not driver or not kinds[driver].startswith(('sg13cmos5l_nor4_', 'sg13cmos5l_a21oi_')):
            continue
        ax,ay = xy[driver]
        fx,fy = xy[chain[-1]]
        if abs(fx-ax)+abs(fy-ay)<140000:
            continue
        end = chain.pop(0) if sink[0]=='PIN' else sink[0]
        bx,by = xy[end]
        size = len(chain)
        # Target 400 um or less on the following stages before site snapping.
        span = max(1,abs(bx-ax)+abs(by-ay))
        first = max(0,span-400000*size)
        for j,inst in enumerate(reversed(chain)):
            offset = first+(span-first)*j//size
            width = widths[kinds[inst]]
            x,y = nearest(ax+(bx-ax)*offset//span,ay+(by-ay)*offset//span,width)
            free[y].difference_update(range(x,x+width,480))
            moves.append(f'    {{{inst}}} {kinds[inst]} {x/1000:.3f} {y/1000:.3f} {orientations[y]}\n')
    cells,rewire=clustered_constants(text,cells,free)
    import json
    repair=json.loads((PHYSICAL / 'hold.json').read_text())
    extras=[];sites=[]
    if len(repair) != 430 or len({(r[0],r[1]) for r in repair}) != 430:
        raise StepError("Unexpected 2+2 hold plan")
    for name,pin,kind in repair:
        if kind not in ("sg13cmos5l_dlygate4sd1_1", "sg13cmos5l_dlygate4sd2_1"):
            raise StepError("Unexpected branch delay cell")
        if name.startswith('localbuf_'):
            entry=plan[int(name.split('_')[1])].split()
            if entry[2] != 'INPUT' or pin != 'A':
                raise StepError(f'Expected isolated SRAM input {name}/{pin}')
            x0,y0=dbu(entry[4]),dbu(entry[5])
            w=widths[entry[3]]
        else:
            if pin != 'D' or name not in flops:
                raise StepError(f'Expected register data input {name}/{pin}')
            x0,y0=xy[name]
            w=widths[kinds[name]]
        wid=widths[kind]
        x,y=nearest(x0+w//2,y0+1890,wid)
        free[y].difference_update(range(x,x+wid,480))
        sites.append(f'    {{padshort_{len(sites)}}} {kind} {x/1000:.3f} {y/1000:.3f} {orientations[y]}\n')
        extras.append(f'    {{{name}}} {pin} {kind} {x/1000:.3f} {y/1000:.3f} {orientations[y]}\n')
    moves += spread(text,cells,widths,orientations,free,plan,splits,moves+sites)
    return plan, splits, extras, moves, rewire

# Reserve disjoint sites for standard-cell spreading after allocating all buffers.
def spread(text,cells,widths,orientations,free,plan,splits,moves):
    import re
    from collections import Counter,defaultdict
    from bisect import bisect_left,bisect_right
    def nm(s): return round(float(s)*1000)
    def parts(x,y,w):
        for i in range(min(16,x//100000),min(16,(x+w-1)//100000)+1):
            a=min(1724160 if i==16 else 100000*(i+1),x+w)-max(i*100000,x)
            for j in range(min(6,y//100000),min(6,(y+3779)//100000)+1):
                b=min(710640 if j==6 else 100000*(j+1),y+3780)-max(j*100000,y)
                yield (i,j),a*b
    cap=Counter()
    for a,b,n in re.findall(r'^ROW \S+ CoreSite (\d+) (\d+) \S+ DO (\d+) BY 1 STEP 480 0 ;',text,re.M):
        cap.update(dict(parts(int(a),int(b),int(n)*480)))
    if sum(cap.values()) != 813406406400:
        raise StepError("Unexpected 2+2 usable area")
    limit={z:int(c*(.791 if 2*c>=(124160 if z[0]==16 else 100000)*(110640 if z[1]==6 else 100000) else .836)) for z,c in cap.items()}
    used=Counter()
    skip=set()
    for line in moves+plan+splits:
        v=line.split()
        if line in moves: skip.add(v[0].strip('{}')); kind,x,y=v[1:4]
        elif line in plan: kind,x,y=v[3:6]
        else: kind='sg13cmos5l_buf_4'; x,y=v[1:3]
        used.update(dict(parts(nm(x),nm(y),widths[kind])))
    pool=defaultdict(list)
    for name,k,x,y in cells:
        if name in skip:continue
        x,y,w=int(x),int(y),widths[k]
        src=dict(parts(x,y,w))
        used.update(src)
        if re.fullmatch(r'_\d+_|(?:wire|place|hold|max_length|max_cap)\d+',name) and not re.search(r'_(?:df|sd|dlh|dll|tie|clk|fill|decap|ant|sg13g2)',k):
            for z in src:pool[z].append((name,k,x,y,w,src))
    area=sum(used.values())
    # Every candidate destination is a whole vacant run. Never reuse a released site.
    gaps=defaultdict(list)
    for y,row in free.items():
        for x in sorted(row):
            if gaps[y] and gaps[y][-1][1]==x:gaps[y][-1][1]+=480
            else:gaps[y].append([x,x+480])
    edits=[];delta=[];shifted=set()
    target=limit.copy()
    for turn,radius in enumerate((31000,40000,47000,55000,60000,66000,72000,76000,85000,100000,115000)):
        # Push into adjacent windows only after creating space on their far side.
        limit=target.copy()
        if turn in (2,3,5,6,8):
            for (u,v),total in list(used.items()):
                extra=total-target[u,v]
                if extra<12000000:continue
                for z in [(u-1,v),(u+1,v),(u,v-1),(u,v+1)]:
                    if z not in cap or used[z]>target[z]:continue
                    limit[z]=min(limit[z],target[z]-int(min(cap[z]*.044,extra*.73+17000000)))

        for z in sorted(cap,key=lambda z:-(used[z]-limit[z])/cap[z]):
            if used[z]<=limit[z]:continue
            i,j=z
            left=i*100000;right=1724160 if i==16 else left+100000
            bottom=j*100000;top=710640 if j==6 else bottom+100000
            candidates=[]
            for name,k,x,y,w,src in pool[z]:
                if name in shifted:continue
                if min(x+w-left,right-x,y+3780-bottom,top-y)>radius:continue
                best=None
                for yp in range(y-(radius//3780)*3780,y+radius+1,3780):
                    rad=radius-abs(yp-y)
                    if not gaps.get(yp):continue
                    # Only choose destinations completely outside the source bin.
                    cross=yp<top and yp+3780>bottom
                    if cross and x-rad+w>left and x+rad<right:continue
                    line=gaps[yp]
                    for a,b in line[max(0,bisect_left(line,[x-rad])-1):bisect_right(line,[x+rad+1])]:
                        if b-a<w:continue
                        coords=[min(b-w,max(x,a))] if not cross else [min(b-w,((left-w)//480)*480),max(a,((right+479)//480)*480)]
                        for xp in coords:
                            if xp<a or xp+w>b or abs(xp-x)>rad:continue
                            dist=abs(xp-x)+abs(yp-y)
                            dst=dict(parts(xp,yp,w))
                            if z in dst or any(used[u]+v>limit[u] for u,v in dst.items()):continue
                            load=max(used[u]/cap[u] for u in dst)
                            cost=(dist+max(0,load-.65)*45000+2500*(name.startswith('hold'))+1800)*((w*3780)/src[z])/(w**.4)
                            cur=(cost,dist,yp,xp)
                            if not best or cur<best:best=cur
                if best:candidates.append((*best,name,k,x,y,w,src))
            for cost,dist,yp,xp,name,k,x,y,w,src in sorted(candidates):
                if used[z]<=limit[z]:break
                dst=dict(parts(xp,yp,w))
                if any(used[u]+v>limit[u] for u,v in dst.items()):continue
                if not all(t in free[yp] for t in range(xp,xp+w,480)):continue
                free[yp].difference_update(range(xp,xp+w,480))
                used.subtract(src);used.update(dst);shifted.add(name)
                delta.append(dist);edits.append(f'    {{{name}}} {k} {xp/1000:.3f} {yp/1000:.3f} {orientations[yp]}\n')
        if all(used[z]<=target[z] for z in cap):break
        for yp,row in free.items():
            gaps[yp]=[]
            for x in sorted(row):
                if gaps[yp] and gaps[yp][-1][1]==x:gaps[yp][-1][1]+=480
                else:gaps[yp].append([x,x+480])
    if sum(used.values()) != area or not set(used) <= set(cap):
        raise StepError("Lost cell area or missing legal row in placement")
    print('SPREAD cells',len(edits),'max_um',max(delta or [0])/1000,'median_um',sorted(delta or [0])[len(delta)//2]/1000,'residual',[(z,round(used[z]/cap[z]*100,2)) for z in cap if used[z]>limit[z]],flush=True)
    return edits

def clustered_constants(text,cells,free):
    # Non-switching DFRBPQ RESET_B tie-offs only. Each original net must have one load.
    import re
    from collections import defaultdict
    radius=24000
    xy={name:(int(x),int(y),kind) for name,kind,x,y in cells}
    eligible={s:t for s,t in re.findall(r'(?m)^    - \S+ \( (\S+) RESET_B \) \( (\S+) L_HI \) \+ USE SIGNAL ;',text)
              if xy[s][2]=='sg13cmos5l_dfrbpq_1' and xy[t][2]=='sg13cmos5l_tiehi' and re.fullmatch(r'_\d+__\d+',t)}
    if len(eligible) != 3054 or len(set(eligible.values())) != 3054:
        raise StepError("Unexpected 2+2 static reset drivers")
    # Work on physical centers. The driver must remain close to each sink.
    def dist(s,t):return abs(xy[s][0]+5520-xy[t][0])+abs(xy[s][1]-xy[t][1])
    buckets=defaultdict(list)
    for s in eligible:
        x,y,k=xy[s]
        buckets[(x+5520)//radius,y//radius].append(s)
    def near(s):
        x,y,_=xy[eligible[s]]
        return sorted((dist(b,eligible[s]),b) for i in range(x//radius-1,x//radius+2)
                    for j in range(y//radius-1,y//radius+2) for b in buckets[i,j]
                    if b!=s and b in eligible and dist(b,eligible[s])<=radius)
    discarded=set(); changes=[]
    for _,s in sorted((len(near(s)),s) for s in eligible):
        if s not in eligible:continue
        if dist(s,eligible[s])<=radius:
            for d,b in near(s)[:2]:
                t=eligible.pop(b);discarded.add(t)
                x,y,_=xy[t];free[y].update(range(x,x+1920,480))
                changes.append('    {'+eligible[s]+'} {'+t+'} {'+b+'}\n')
        del eligible[s]
    print('SHARE constant RESET_B ties saved',len(discarded),flush=True)
    return [c for c in cells if c[0] not in discarded],changes


class RelocateAndRoute(DetailedRouting):
    """Use the installed DetailedRouting script, after a checked placement ECO."""

    def get_script_path(self):
        return str(PHYSICAL / "reroute.tcl")

    def run(self, state_in, **kwargs):
        plan = (PHYSICAL / self.plan_file).read_text()
        if len(plan.splitlines()) != self.moves + 2:
            raise StepError(f"Unexpected move count in {self.plan_file}")
        (Path(self.step_dir) / "patch.tcl").write_text(plan)
        return super().run(state_in, **kwargs)


@Step.factory.register()
class SpreadRoute(RelocateAndRoute):
    id = "Project.SpreadRoute"
    name = "Distribute cells and shorten complex output paths"
    plan_file = "rfine.tcl"
    moves = 1141


@Step.factory.register()
class SpreadAntenna(RepairAntennasPostDRT):
    id = "Project.SpreadAntenna"
    name = "Repair antennas after spreading"


@Step.factory.register()
class BoundaryRoute(RelocateAndRoute):
    id = "Project.BoundaryRoute"
    name = "Relieve sliding-window peaks and reduce SRAM detours"
    plan_file = "rbound.tcl"
    moves = 17


@Step.factory.register()
class BoundaryAntenna(RepairAntennasPostDRT):
    id = "Project.BoundaryAntenna"
    name = "Repair antennas after local density changes"


@Step.factory.register()
class FinishRoute(RelocateAndRoute):
    id = "Project.FinishRoute"
    name = "Reduce excess wire capacitance beside data SRAM"
    plan_file = "rfinal.tcl"
    moves = 2


@Step.factory.register()
class FinishAntenna(RepairAntennasPostDRT):
    id = "Project.FinishAntenna"
    name = "Repair antennas on the completed route"
