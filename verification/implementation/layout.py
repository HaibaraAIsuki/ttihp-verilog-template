#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Verify IHP view fingerprints and flow checks. Supply the exact runs/wokwi/final folder."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import sys

HERE=Path(__file__).resolve().parent
REFERENCE=HERE.parents[1]/'evidence/v10/physical'
CORNERS=('nom_fast_1p32V_m40C','nom_typ_1p20V_25C','nom_slow_1p08V_125C')


def digest(path):
    data = path.read_bytes()
    if path.suffix == ".spef":
        data = b"".join(x for x in data.splitlines(True) if not x.startswith(b"*DATE "))
    elif path.suffix == ".sdf":
        data,n=re.subn(rb'^ \(DATE "[^"]*"\)\n',b'',data,flags=re.M)
        assert n==1
    elif path.suffix == ".gds":
        data = bytearray(data)
        pos = 0
        while pos < len(data):
            size = int.from_bytes(data[pos:pos+2], "big")
            if size < 4 or size % 2 or pos + size > len(data):
                raise ValueError(f"Invalid GDS record at {pos}")
            if data[pos+2] in (1, 5):  # BGNLIB and BGNSTR timestamps only
                if size != 28 or data[pos+3] != 2:
                    raise ValueError(f"Unexpected GDS time record at {pos}")
                data[pos+4:pos+size] = bytes(24)
            pos += size
    return hashlib.sha256(data).hexdigest()


def measure(folder):
    differences=[]
    expected_views={'def':'def/*.def','nl':'nl/*.nl.v','pnl':'pnl/*.pnl.v','sdc':'sdc/*.sdc',
                    'spef':'spef/nom/*.spef','gds':'gds/*.gds','lef':'lef/*.lef'}
    expected_views.update({c:'sdf/'+c+'/*.sdf' for c in CORNERS})
    views={}
    for k,pattern in expected_views.items():
        path,=folder.glob(pattern)
        assert path.stat().st_size>0
        views[k]=digest(path)
    metrics = json.loads((folder / "metrics.json").read_text())
    expected_zero = (
        "route__drc_errors", "antenna__violating__nets", "antenna__violating__pins",
        "design__disconnected_pin__count", "design__critical_disconnected_pin__count",
        "design__lvs_error__count", "design__xor_difference__count",
        "magic__illegal_overlap__count", "route__antenna_violation__count",
        "design__power_grid_violation__count", "design__power_grid_violation__count__net:VPWR",
        "design__power_grid_violation__count__net:VGND", "design__lint_error__count", "design__instance_unmapped__count",
        "timing__drv__floating__nets", "timing__drv__floating__pins",
        "synthesis__check_error__count", "design__inferred_latch__count",
        "flow__errors__count", "design__violations",
    )
    zero=set(expected_zero)
    for label in expected_zero:
        zero.add(label)
        if metrics.get(label) != 0:
            differences.append(label)
    for kind in ("device_difference", "net_difference", "property_fail",
                 "unmatched_device", "unmatched_net", "unmatched_pin"):
        label = "design__lvs_" + kind + "__count"
        zero.add(label)
        if metrics.get(label) != 0:
            differences.append(label)
    for c in ("", "nom_slow_1p08V_125C", "nom_fast_1p32V_m40C", "nom_typ_1p20V_25C"):
        suffix = "__corner:" + c if c else ""
        checks = ["timing__unannotated_net_filtered__count"]
        for kind in ("fanout", "slew", "cap"):
            checks.append("design__max_" + kind + "_violation__count")
        for kind, floor in (("setup", 2), ("hold", 0.080)):
            checks.extend("timing__" + kind + key
                          for key in ("__tns", "_vio__count", "_r2r_vio__count"))
            label = "timing__" + kind + "__ws" + suffix
            value = float(metrics.get(label, "nan"))
            if not math.isfinite(value) or value < floor:
                differences.append(label)
        for key in checks:
            zero.add(key+suffix)
            if metrics.get(key + suffix) != 0:
                differences.append(key + suffix)
    if differences:
        raise SystemExit("Review changed views or metrics before reusing measurements: "
                         + ", ".join(differences))
    assert metrics['design__instance__count__macros']==6 and metrics['design__io']==45
    assert metrics['design__die__bbox']=='0.0 0.0 1724.16 710.64'
    assert metrics['design__core__bbox']=='2.88 3.78 1721.28 706.86'
    terms=['route__net','route__vias','route__vias__singlecut','route__vias__multicut',
           'route__wirelength','route__wirelength__max','design__instance__count',
           'design__instance__count__stdcell','design__instance__area__stdcell','design__lint_warning__count',
           'design__instance__area__macros','design__instance__count__macros','power__total',
           'design_powergrid__drop__worst__net:VPWR','design_powergrid__drop__worst__net:VGND']
    for suffix in ['']+['__corner:'+c for c in CORNERS]:
        terms+=[k+suffix for k in ('clock__skew__worst_hold','clock__skew__worst_setup',
                                   'timing__setup__ws','timing__hold__ws','timing__unannotated_net__count')]
    assert all(math.isfinite(float(metrics[k])) for k in terms)
    return dict(views=views,metrics={k:metrics[k] for k in sorted(terms)},zero=sorted(zero))


def main():
    if not __debug__:
        sys.exit('Enable assertions')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('final',type=Path)
    g=p.add_mutually_exclusive_group()
    g.add_argument('--release',action='store_true',help='compare to the released 2+2')
    g.add_argument('--record',type=Path,help='create a new candidate record only')
    a=p.parse_args()
    measured=measure(a.final)
    if a.record:
        with a.record.open('x') as f:
            json.dump(measured,f,indent=2)
            f.write('\n')
        print('Recorded new candidate. A record alone does not establish identity.')
        return
    name='release' if a.release else 'selected'
    expected=json.loads((REFERENCE/name/'layout.json').read_text())
    assert measured['views']==expected['views'],[k for k,v in measured['views'].items()
                                                if expected['views'].get(k)!=v]
    assert measured['zero']==expected['zero']
    for k,old in expected['metrics'].items():
        actual=measured['metrics'][k]
        assert math.isclose(float(actual),float(old),abs_tol=1.e-8,rel_tol=1.e-8),(k,actual,old)
    print('PASS',name,len(measured['views']),'views and',len(measured['zero']),'zero-error metrics')


if __name__=='__main__':
    main()
